"""SentinelAI v2 — family-aware training (weighted binary + 5-class multiclass).

Owner: Person 1 (AI/ML).
Run:   python -m ml.train_v2

What this script does NOT do:
- It never retrains, overwrites or re-saves v1 (models/pipeline.joblib,
  config.json, manifest.json). v1 is loaded read-only, after its SHA-256 is
  checked against models/manifest.json, and only to score the validation split.
- It never loads KDDTest+ or KDDTest-21.

Protocol (same rules as v1, so the comparison is fair):
1. KDDTrain+ only; 80/20 split stratified by family, seed 42 (split_train_validation).
2. Same XGBoost hyperparameters as v1; same threshold grid and FPR cap
   (choose_threshold from ml.train). v1 keeps its frozen threshold.
3. Family weights are computed on the TRAIN split only:
       weight(family) = (n_normal / n_family) ** WEIGHT_POWER
4. Candidates:
   - binary_weighted : binary XGBoost + family sample weights.
   - multiclass      : 5-class XGBoost (normal, DoS, Probe, R2L, U2R) + the same
                       weights. Binary attack score = 1 - P(normal), so it goes
                       through the same threshold rule as the binary models.
5. Uncertainty: bootstrap 95% CIs on validation + exact McNemar test vs v1.
6. Nothing is auto-promoted. v1 stays the production model until a human
   decides, using validation evidence only, and writes the decision down.

Honesty note recorded in the manifest: v2 was designed after v1's KDDTest+
results were observed. Any KDDTest+ evaluation of v2 must follow a protocol
written down before it is run, and be run once.

Writes: models/v2/pipeline_binary_weighted.joblib, models/v2/pipeline_multiclass.joblib,
models/v2/config.json, models/v2/validation_metrics.json, models/v2/manifest.json.
"""

import json
import platform
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from scipy.stats import binomtest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from ml.metrics import apply_threshold, attack_scores, binary_metrics
from ml.prepare_data import sha256, write_json
from ml.preprocessing import (
    FAMILIES,
    MODELS_DIR,
    PROJECT_ROOT,
    RANDOM_STATE,
    TRAIN_FILE,
    build_preprocessor,
    load_raw,
    split_features_labels,
    split_train_validation,
)
from ml.train import FPR_CAP, THRESHOLD_GRID, choose_threshold

V1_PIPELINE_PATH = MODELS_DIR / "pipeline.joblib"
V1_CONFIG_PATH = MODELS_DIR / "config.json"
V1_MANIFEST_PATH = MODELS_DIR / "manifest.json"
V2_DIR = MODELS_DIR / "v2"

ATTACK_FAMILIES = [f for f in FAMILIES if f != "normal"]  # DoS, Probe, R2L, U2R
CLASS_TO_ID = {family: i for i, family in enumerate(FAMILIES)}  # normal = 0
WEIGHT_POWER = 0.5  # sqrt: softer than raw inverse frequency (U2R ~36x, not ~1300x)
N_BOOTSTRAP = 1000

# Identical to v1's XGBoost so that the only change is the family information.
XGB_PARAMS = dict(n_estimators=300, max_depth=6, learning_rate=0.1, tree_method="hist",
                  n_jobs=-1, random_state=RANDOM_STATE)


# --------------------------------------------------------------------------- helpers

def family_weights(fam_train: pd.Series, power: float = WEIGHT_POWER) -> dict[str, float]:
    """Per-family sample weight, computed from the training split only."""
    counts = fam_train.value_counts()
    missing = [f for f in FAMILIES if f not in counts]
    if missing:
        raise ValueError(f"Families absent from training split: {missing}")
    ref = counts["normal"]
    return {f: float((ref / counts[f]) ** power) for f in FAMILIES}


def encode_families(fam: pd.Series) -> np.ndarray:
    """normal/DoS/Probe/R2L/U2R -> 0..4 in FAMILIES order. Unknown names raise."""
    unknown = sorted(set(fam) - set(CLASS_TO_ID))
    if unknown:
        raise ValueError(f"Unknown families: {unknown}")
    return fam.map(CLASS_TO_ID).to_numpy(dtype=int)


def per_family_detection(fam: pd.Series, pred_binary: np.ndarray) -> dict[str, dict]:
    """Share of each attack family flagged as attack, with its sample count."""
    fam = np.asarray(fam)
    out = {}
    for f in ATTACK_FAMILIES:
        mask = fam == f
        out[f] = {"recall": float(pred_binary[mask].mean()) if mask.any() else None,
                  "n": int(mask.sum())}
    return out


def _rates(y, pred, fam):
    tp = np.sum((y == 1) & (pred == 1)); fn = np.sum((y == 1) & (pred == 0))
    fp = np.sum((y == 0) & (pred == 1)); tn = np.sum((y == 0) & (pred == 0))
    recall = tp / (tp + fn) if tp + fn else np.nan
    precision = tp / (tp + fp) if tp + fp else np.nan
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else np.nan
    row = {"recall": recall, "f1": f1, "false_positive_rate": fp / (fp + tn) if fp + tn else np.nan}
    for f in ATTACK_FAMILIES:
        m = fam == f
        row[f"{f}_recall"] = pred[m].mean() if m.any() else np.nan
    return row


def bootstrap_ci(y_true, pred, fam, n_boot: int = N_BOOTSTRAP, seed: int = RANDOM_STATE) -> dict:
    """Percentile 95% CIs by resampling validation rows with replacement."""
    y = np.asarray(y_true); p = np.asarray(pred); f = np.asarray(fam)
    rng = np.random.default_rng(seed)
    samples = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        samples.append(_rates(y[idx], p[idx], f[idx]))
    df = pd.DataFrame(samples)
    return {col: {"low": float(np.nanpercentile(df[col], 2.5)),
                  "high": float(np.nanpercentile(df[col], 97.5))} for col in df.columns}


def mcnemar_exact(y_true, pred_a, pred_b) -> dict:
    """Exact McNemar test: do A and B make significantly different errors?"""
    y = np.asarray(y_true)
    a_ok = np.asarray(pred_a) == y
    b_ok = np.asarray(pred_b) == y
    only_a = int(np.sum(a_ok & ~b_ok))  # A right, B wrong
    only_b = int(np.sum(~a_ok & b_ok))  # B right, A wrong
    n = only_a + only_b
    p_value = 1.0 if n == 0 else float(binomtest(min(only_a, only_b), n, 0.5).pvalue)
    return {"only_a_correct": only_a, "only_b_correct": only_b,
            "p_value": p_value, "significant_at_0.05": p_value < 0.05}


# --------------------------------------------------------------------------- models

def load_v1_frozen():
    """Load v1 read-only after verifying its SHA-256 against the manifest."""
    manifest = json.loads(V1_MANIFEST_PATH.read_text())
    actual = sha256(V1_PIPELINE_PATH)
    if actual != manifest["pipeline_sha256"]:
        raise RuntimeError("v1 pipeline SHA-256 does not match models/manifest.json")
    threshold = json.loads(V1_CONFIG_PATH.read_text())["threshold"]
    return joblib.load(V1_PIPELINE_PATH), float(threshold), actual


def binary_pipeline() -> Pipeline:
    return Pipeline([
        ("preprocess", build_preprocessor(scale_numeric=False)),
        ("model", XGBClassifier(**XGB_PARAMS, eval_metric="logloss")),
    ])


def multiclass_pipeline() -> Pipeline:
    return Pipeline([
        ("preprocess", build_preprocessor(scale_numeric=False)),
        ("model", XGBClassifier(**XGB_PARAMS, objective="multi:softprob",
                                eval_metric="mlogloss")),
    ])


def binary_report(name, y_val, scores, fam_val, threshold=None) -> tuple[dict, np.ndarray]:
    """Binary metrics at a given threshold, or at the one chosen by v1's rule."""
    sweep = None
    if threshold is None:
        threshold, sweep = choose_threshold(y_val, scores)
    pred = apply_threshold(scores, threshold)
    report = {
        "model": name,
        "threshold": float(threshold),
        "threshold_source": "frozen v1 config" if sweep is None else
                            f"max validation F1 s.t. FPR <= {FPR_CAP}",
        **binary_metrics(y_val, pred),
        "family_detection": per_family_detection(fam_val, pred),
        "bootstrap_95ci": bootstrap_ci(y_val, pred, fam_val),
    }
    if sweep is not None:
        report["threshold_sweep"] = sweep
    return report, pred


def multiclass_report(y_fam_val: np.ndarray, proba: np.ndarray) -> dict:
    """Family identification quality (argmax), separate from binary detection."""
    pred = proba.argmax(axis=1)
    labels = list(range(len(FAMILIES)))
    p, r, f1, n = precision_recall_fscore_support(y_fam_val, pred, labels=labels, zero_division=0)
    return {
        "classes": FAMILIES,
        "per_class": {fam: {"precision": float(p[i]), "recall": float(r[i]),
                            "f1": float(f1[i]), "n": int(n[i])} for i, fam in enumerate(FAMILIES)},
        "macro_f1": float(np.mean(f1)),
        "confusion_matrix": {"rows_true_cols_pred": FAMILIES,
                             "values": confusion_matrix(y_fam_val, pred, labels=labels).tolist()},
    }


# --------------------------------------------------------------------------- main

def main() -> None:
    df = load_raw(TRAIN_FILE)
    train_df, val_df = split_train_validation(df)
    X_train, y_train, fam_train = split_features_labels(train_df)
    X_val, y_val, fam_val = split_features_labels(val_df)
    print(f"train={len(X_train)} validation={len(X_val)}  (KDDTest+ not loaded)")

    weights = family_weights(fam_train)
    w_train = fam_train.map(weights).to_numpy()
    print("family weights:", {k: round(v, 2) for k, v in weights.items()})

    # v1: frozen reference, scored with its own frozen threshold.
    v1, v1_threshold, v1_hash = load_v1_frozen()
    v1_report, v1_pred = binary_report("v1_xgboost_frozen", y_val,
                                       attack_scores(v1, X_val), fam_val, v1_threshold)

    # v2a: binary + family weights.
    t0 = time.perf_counter()
    bw = binary_pipeline().fit(X_train, y_train, model__sample_weight=w_train)
    bw_fit = time.perf_counter() - t0
    bw_report, bw_pred = binary_report("binary_weighted", y_val,
                                       attack_scores(bw, X_val), fam_val)
    bw_report["fit_seconds"] = round(bw_fit, 2)

    # v2b: 5-class + family weights.
    t0 = time.perf_counter()
    mc = multiclass_pipeline().fit(X_train, encode_families(fam_train),
                                   model__sample_weight=w_train)
    mc_fit = time.perf_counter() - t0
    mc_proba = mc.predict_proba(X_val)
    mc_report, mc_pred = binary_report("multiclass", y_val, 1.0 - mc_proba[:, CLASS_TO_ID["normal"]],
                                       fam_val)
    mc_report["fit_seconds"] = round(mc_fit, 2)
    mc_report["family_identification"] = multiclass_report(encode_families(fam_val), mc_proba)

    comparisons = {
        "binary_weighted_vs_v1": mcnemar_exact(y_val, bw_pred, v1_pred),
        "multiclass_vs_v1": mcnemar_exact(y_val, mc_pred, v1_pred),
    }

    # ---- save v2 artifacts (never touching v1)
    V2_DIR.mkdir(parents=True, exist_ok=True)
    paths = {"binary_weighted": V2_DIR / "pipeline_binary_weighted.joblib",
             "multiclass": V2_DIR / "pipeline_multiclass.joblib"}
    joblib.dump(bw, paths["binary_weighted"])
    joblib.dump(mc, paths["multiclass"])
    trained_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    write_json(V2_DIR / "config.json", {
        "status": "candidate — not promoted; v1 remains the production model",
        "binary_weighted": {"file": paths["binary_weighted"].name,
                            "threshold": bw_report["threshold"]},
        "multiclass": {"file": paths["multiclass"].name, "threshold": mc_report["threshold"],
                       "classes": FAMILIES, "attack_score": "1 - P(normal)"},
        "family_weights": weights, "weight_power": WEIGHT_POWER,
        "trained_at": trained_at, "random_state": RANDOM_STATE,
    })
    write_json(V2_DIR / "validation_metrics.json", {
        "split": "validation (20% of KDDTrain+, stratified by family, seed 42)",
        "selection_criterion": f"max validation F1 subject to FPR <= {FPR_CAP}, grid {THRESHOLD_GRID[0]}..{THRESHOLD_GRID[-1]}",
        "bootstrap": f"{N_BOOTSTRAP} resamples, percentile 95% CI",
        "results": [v1_report, bw_report, mc_report],
        "mcnemar_exact": comparisons,
    })
    write_json(V2_DIR / "manifest.json", {
        "artifacts": {k: {"file": p.name, "sha256": sha256(p)} for k, p in paths.items()},
        "reference_v1": {"file": V1_PIPELINE_PATH.name, "sha256": v1_hash, "modified": False},
        "score_calibrated": False,
        "developed_after_v1_test_results_observed": True,
        "test_data_used": False,
        "training_data": {"file": TRAIN_FILE.name, "sha256": sha256(TRAIN_FILE),
                          "train_rows": len(X_train), "validation_rows": len(X_val)},
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "xgboost": xgboost.__version__, "joblib": joblib.__version__,
                     "numpy": np.__version__, "pandas": pd.__version__},
        "trained_at": trained_at,
        "command": "python -m ml.train_v2",
    })

    # ---- console summary
    print(f"\n{'model':22s} {'thr':>5s} {'recall':>7s} {'f1':>7s} {'fpr':>7s} "
          + " ".join(f"{f:>12s}" for f in ATTACK_FAMILIES))
    for r in [v1_report, bw_report, mc_report]:
        fams = " ".join(f"{r['family_detection'][f]['recall']:.3f} (n={r['family_detection'][f]['n']:>4d})"
                        .rjust(12) for f in ATTACK_FAMILIES)
        print(f"{r['model']:22s} {r['threshold']:5.2f} {r['recall']:7.4f} {r['f1']:7.4f} "
              f"{r['false_positive_rate']:7.4f} {fams}")
    print("\nMcNemar vs v1:")
    for k, c in comparisons.items():
        print(f"  {k:24s} only_v2_right={c['only_a_correct']:3d} only_v1_right={c['only_b_correct']:3d} "
              f"p={c['p_value']:.3f}")
    print("\nMulticlass family identification (validation):")
    for fam, m in mc_report["family_identification"]["per_class"].items():
        print(f"  {fam:7s} precision={m['precision']:.3f} recall={m['recall']:.3f} n={m['n']}")
    print(f"\nSaved to {V2_DIR.relative_to(PROJECT_ROOT)}/  (v1 untouched)")


if __name__ == "__main__":
    main()
