"""Generalization analysis inside KDDTrain+: LOAO and LOFO.

Owner: Person 1 (AI/ML).
Run:   python -m ml.generalization

- LOAO (Leave-One-Attack-Type-Out): for each attack type T (e.g. neptune), retrain the v1
  XGBoost recipe on the train split WITHOUT any row of T, then measure how many rows of T
  are still flagged as Attack. Other types of T's family stay in training, so this
  measures "a new variant of a known family".
- LOFO (Leave-One-Family-Out): same, but the whole family (DoS, Probe, R2L or U2R) is
  removed. This measures "a completely new kind of attack" (harder).

Rules:
- KDDTest+ / KDDTest-21 are never loaded.
- Held-out rows = every KDDTrain+ row of the held-out group (train and validation parts);
  none of them is used for fitting. The threshold is fixed at v1's frozen 0.4, so held-out
  rows are never used to pick it either.
- FPR is measured on the normal rows of the validation split (never fitted on).
- The frozen v1 model is never modified. It is loaded read-only (hash checked) to give the
  "seen" reference: detection of each type in the validation split when it WAS in training.

Writes: models/v2/generalization.json (committed, dashboard-ready)
        data/processed/generalization_scores.npz (git-ignored; reused by ml.novelty)
"""

import json
import time

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from ml.metrics import apply_threshold, attack_scores
from ml.prepare_data import write_json
from ml.preprocessing import (
    FAMILIES,
    FEATURE_COLUMNS,
    LABEL_COLUMN,
    MODELS_DIR,
    NORMAL_LABEL,
    PROCESSED_DIR,
    PROJECT_ROOT,
    TRAIN_FILE,
    load_raw,
    split_train_validation,
    to_attack_category,
    to_binary_label,
)
from ml.train import candidate_pipelines

V2_DIR = MODELS_DIR / "v2"
GENERALIZATION_PATH = V2_DIR / "generalization.json"
SCORES_PATH = PROCESSED_DIR / "generalization_scores.npz"
ATTACK_FAMILIES = [f for f in FAMILIES if f != "normal"]


def clopper_pearson(k: int, n: int, confidence: float = 0.95) -> list[float] | None:
    """Exact binomial 95% CI for k successes out of n. None when n == 0."""
    if n == 0:
        return None
    ci = binomtest(int(k), int(n)).proportion_ci(confidence_level=confidence, method="exact")
    return [float(ci.low), float(ci.high)]


def rate(pred: np.ndarray) -> dict:
    """Detected count, n, rate and exact 95% CI for a 0/1 prediction array."""
    pred = np.asarray(pred)
    k, n = int(pred.sum()), int(len(pred))
    return {"detected": k, "n": n, "rate": k / n if n else None, "ci95": clopper_pearson(k, n)}


def held_out_mask(df: pd.DataFrame, group: str, kind: str) -> pd.Series:
    """Rows belonging to the held-out group: an attack type (loao) or a family (lofo)."""
    if kind == "loao":
        return df[LABEL_COLUMN] == group
    if kind == "lofo":
        return to_attack_category(df[LABEL_COLUMN]) == group
    raise ValueError(f"kind must be 'loao' or 'lofo', got {kind!r}")


def fold_split(train_df: pd.DataFrame, full_df: pd.DataFrame, group: str, kind: str):
    """(fit rows, held-out rows). Fit = train split minus the group; held-out = all its rows."""
    fit_df = train_df[~held_out_mask(train_df, group, kind)]
    held_df = full_df[held_out_mask(full_df, group, kind)]
    return fit_df, held_df


def run_folds(df, train_df, val_df, kind, threshold) -> tuple[list[dict], dict]:
    """Retrain the v1 recipe once per held-out group. Returns (rows, raw score arrays)."""
    val_normal = val_df[val_df[LABEL_COLUMN] == NORMAL_LABEL]
    groups = (sorted(set(df[LABEL_COLUMN]) - {NORMAL_LABEL}) if kind == "loao" else ATTACK_FAMILIES)
    rows, arrays = [], {}
    for group in groups:
        fit_df, held_df = fold_split(train_df, df, group, kind)
        t0 = time.perf_counter()
        pipe = candidate_pipelines()["xgboost"]
        pipe.fit(fit_df[FEATURE_COLUMNS], to_binary_label(fit_df[LABEL_COLUMN]))
        held_scores = attack_scores(pipe, held_df[FEATURE_COLUMNS])
        normal_scores = attack_scores(pipe, val_normal[FEATURE_COLUMNS])
        det = rate(apply_threshold(held_scores, threshold))
        fpr = rate(apply_threshold(normal_scores, threshold))
        family = (to_attack_category(held_df[LABEL_COLUMN]).iloc[0] if kind == "loao" else group)
        rows.append({
            "held_out": group, "family": family,
            "detection": det,
            "false_positive_rate": {"rate": fpr["rate"], "fp": fpr["detected"],
                                    "n_normal": fpr["n"], "ci95": fpr["ci95"]},
            "rows_removed_from_training": int(len(train_df) - len(fit_df)),
            "fit_seconds": round(time.perf_counter() - t0, 1),
        })
        arrays[f"{kind}|{group}|held_index"] = held_df.index.to_numpy()
        arrays[f"{kind}|{group}|held_scores"] = held_scores
        arrays[f"{kind}|{group}|normal_scores"] = normal_scores
        print(f"{kind} {group:16s} n={det['n']:6d} detected={det['rate']:.3f} "
              f"CI=[{det['ci95'][0]:.3f},{det['ci95'][1]:.3f}] fpr={fpr['rate']:.4f}")
    arrays["val_normal_index"] = val_normal.index.to_numpy()
    return rows, arrays


def seen_reference(val_df, threshold) -> dict:
    """Frozen v1 detection per attack type on validation (type WAS seen in training)."""
    from ml.train_v2 import load_v1_frozen

    v1, v1_threshold, _ = load_v1_frozen()
    assert v1_threshold == threshold
    attacks = val_df[val_df[LABEL_COLUMN] != NORMAL_LABEL]
    pred = apply_threshold(attack_scores(v1, attacks[FEATURE_COLUMNS]), threshold)
    out = {}
    for name in sorted(attacks[LABEL_COLUMN].unique()):
        out[name] = rate(pred[(attacks[LABEL_COLUMN] == name).to_numpy()])
    return out


def family_summary(loao_rows: list[dict]) -> dict:
    """Per family: pooled detection over all its held-out types, and the macro mean."""
    out = {}
    for fam in ATTACK_FAMILIES:
        rs = [r for r in loao_rows if r["family"] == fam]
        k = sum(r["detection"]["detected"] for r in rs)
        n = sum(r["detection"]["n"] for r in rs)
        out[fam] = {"types": len(rs), "pooled": {"detected": k, "n": n, "rate": k / n if n else None,
                                                 "ci95": clopper_pearson(k, n)},
                    "macro_mean_rate": float(np.mean([r["detection"]["rate"] for r in rs])) if rs else None}
    return out


def chart_rows(rows: list[dict], seen: dict | None = None) -> list[dict]:
    """Flat rows for a Plotly bar chart with error bars."""
    out = []
    for r in rows:
        d = r["detection"]
        item = {"held_out": r["held_out"], "family": r["family"], "n": d["n"],
                "detection_rate": d["rate"], "ci_low": d["ci95"][0], "ci_high": d["ci95"][1]}
        if seen is not None:
            s = seen.get(r["held_out"])
            item["seen_detection_rate"] = s["rate"] if s else None
            item["seen_n"] = s["n"] if s else 0
        out.append(item)
    return out


def main() -> None:
    threshold = json.loads((MODELS_DIR / "config.json").read_text())["threshold"]
    df = load_raw(TRAIN_FILE)
    train_df, val_df = split_train_validation(df)
    print(f"KDDTrain+ only. train={len(train_df)} validation={len(val_df)} threshold={threshold}")

    seen = seen_reference(val_df, threshold)
    loao, a1 = run_folds(df, train_df, val_df, "loao", threshold)
    lofo, a2 = run_folds(df, train_df, val_df, "lofo", threshold)

    write_json(GENERALIZATION_PATH, {
        "description": "Generalization to unseen attacks inside KDDTrain+ (KDDTest+ not used).",
        "developed_after_observing_v1_test_results": True,
        "model_recipe": "v1 XGBoost (same hyperparameters), retrained per fold",
        "threshold": threshold,
        "threshold_source": "frozen v1 config (not tuned on held-out rows)",
        "held_out_rows": "all KDDTrain+ rows of the held-out group; none used for fitting",
        "fpr_rows": "normal rows of the validation split",
        "ci_method": "Clopper-Pearson exact 95%",
        "loao": {"per_type": loao, "per_family": family_summary(loao),
                 "chart": chart_rows(loao, seen)},
        "lofo": {"per_family": lofo, "chart": chart_rows(lofo)},
        "seen_reference_v1_validation": seen,
    })
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(SCORES_PATH, **{**a1, **a2})  # val_normal_index is identical in both
    print(f"Wrote {GENERALIZATION_PATH.relative_to(PROJECT_ROOT)} and {SCORES_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
