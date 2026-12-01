"""Single pre-registered v2 evaluation on KDDTest+ and KDDTest-21.

Owner: Person 1 (AI/ML).
Run:   python -m ml.evaluate_v2         (exactly once; see docs/v2_test_protocol.md)

Label: developed after observing v1 test results. Nothing here may be used for tuning.
Refuses to run again if models/v2/test_metrics.json exists, unless --rerun-reason is given
(the reason is stored with the new output; the first output must be kept in Git history).
"""

import argparse
import json
from datetime import datetime, timezone

import joblib
import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from ml.generalization import rate
from ml.metrics import apply_threshold, attack_scores, binary_metrics
from ml.novelty import IFOREST_PATH, NOVELTY_CONFIG_PATH, hybrid_status, novelty_scores
from ml.prepare_data import sha256, write_json
from ml.preprocessing import (
    FAMILIES, FEATURE_COLUMNS, LABEL_COLUMN, MODELS_DIR, PROJECT_ROOT, TEST21_FILE, TEST_FILE,
    TRAIN_FILE, load_raw, split_features_labels,
)

V2_DIR = MODELS_DIR / "v2"
TEST_METRICS_PATH = V2_DIR / "test_metrics.json"
ATTACK_FAMILIES = [f for f in FAMILIES if f != "normal"]


def load_verified(path, expected_sha256: str):
    """Load a joblib artifact only if its SHA-256 matches the manifest (joblib runs code)."""
    actual = sha256(path)
    if actual != expected_sha256:
        raise RuntimeError(f"SHA-256 mismatch for {path.name}; refusing to load")
    return joblib.load(path)


def family_detection(fam, flags) -> dict:
    fam, flags = np.asarray(fam), np.asarray(flags)
    return {f: rate(flags[fam == f]) for f in ATTACK_FAMILIES}


def evaluate_file(path, v1, threshold, iforest, t_if, multiclass, train_labels) -> dict:
    df = load_raw(path)
    X, y, fam = split_features_labels(df)
    xgb_flag = apply_threshold(attack_scores(v1, X), threshold)
    nov = novelty_scores(iforest, X)
    if_flag = (nov > t_if).astype(int)
    status = hybrid_status(xgb_flag, nov, t_if)
    hyb_flag = (status > 0).astype(int)

    unseen_mask = ~df[LABEL_COLUMN].isin(train_labels).to_numpy()
    unseen_types = sorted(df.loc[unseen_mask, LABEL_COLUMN].unique())
    yv = y.to_numpy()

    detectors = {}
    for name, flags in [("xgb", xgb_flag), ("iforest", if_flag), ("hybrid", hyb_flag)]:
        per_type = {t: rate(flags[(df[LABEL_COLUMN] == t).to_numpy()]) for t in unseen_types}
        detectors[name] = {**binary_metrics(yv, flags), "family_detection": family_detection(fam, flags),
                           "unseen_types_pooled": rate(flags[unseen_mask]),
                           "unseen_types": per_type}

    states = {}
    for code, label in [(0, "normal_activity"), (1, "detected_attack"), (2, "suspicious_unknown")]:
        m = status == code
        states[label] = {"rows": int(m.sum()), "true_attacks": int(yv[m].sum()),
                         "true_normals": int((yv[m] == 0).sum()),
                         "share_true_attacks": float(yv[m].mean()) if m.any() else None}

    proba = multiclass.predict_proba(X)
    pred_fam = np.array(FAMILIES)[proba.argmax(axis=1)]
    p, r, f1, n = precision_recall_fscore_support(fam, pred_fam, labels=FAMILIES, zero_division=0)
    mc = {"per_class": {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f1[i]),
                            "n": int(n[i])} for i, c in enumerate(FAMILIES)},
          "macro_f1": float(np.mean(f1)),
          "confusion_matrix": {"rows_true_cols_pred": FAMILIES,
                               "values": confusion_matrix(fam, pred_fam, labels=FAMILIES).tolist()}}

    return {"file": path.name, "sha256": sha256(path), "rows": int(len(df)),
            "unseen_attack_types": unseen_types, "unseen_rows": int(unseen_mask.sum()),
            "detectors": detectors, "three_state_status": states, "multiclass_identification": mc}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rerun-reason", default=None)
    args = parser.parse_args()
    if TEST_METRICS_PATH.exists() and not args.rerun_reason:
        raise SystemExit(f"{TEST_METRICS_PATH.name} exists: the pre-registered test was already run.")

    from ml.train_v2 import load_v1_frozen

    v1, threshold, v1_hash = load_v1_frozen()
    nov_cfg = json.loads(NOVELTY_CONFIG_PATH.read_text())
    iforest = load_verified(IFOREST_PATH, nov_cfg["iforest_sha256"])
    v2_manifest = json.loads((V2_DIR / "manifest.json").read_text())
    multiclass = load_verified(V2_DIR / "pipeline_multiclass.joblib",
                               v2_manifest["artifacts"]["multiclass"]["sha256"])
    t_if = nov_cfg["novelty_threshold"]
    train_labels = set(load_raw(TRAIN_FILE)[LABEL_COLUMN])

    results = {name: evaluate_file(path, v1, threshold, iforest, t_if, multiclass, train_labels)
               for name, path in [("kddtest_plus", TEST_FILE), ("kddtest_21", TEST21_FILE)]}
    write_json(TEST_METRICS_PATH, {
        "label": "developed after observing v1 test results",
        "protocol": "docs/v2_test_protocol.md",
        "executed_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "rerun_reason": args.rerun_reason,
        "xgb_threshold": threshold, "novelty_threshold": t_if, "budget": nov_cfg["budget"],
        "artifacts_sha256": {"v1": v1_hash, "iforest": nov_cfg["iforest_sha256"],
                             "multiclass": v2_manifest["artifacts"]["multiclass"]["sha256"]},
        "results": results,
    })
    for name, res in results.items():
        print(f"== {name} ({res['rows']} rows, {res['unseen_rows']} rows of unseen types)")
        for det, m in res["detectors"].items():
            fd = " ".join(f"{f}={m['family_detection'][f]['rate']:.3f}" for f in ATTACK_FAMILIES)
            print(f"  {det:8s} acc={m['accuracy']:.4f} prec={m['precision']:.4f} rec={m['recall']:.4f} "
                  f"f1={m['f1']:.4f} fpr={m['false_positive_rate']:.4f} unseen={m['unseen_types_pooled']['rate']:.3f}  {fd}")
        print("  status:", {k: (v["rows"], v["share_true_attacks"]) for k, v in res["three_state_status"].items()})
        mc = res["multiclass_identification"]
        print("  multiclass:", {c: (round(v["precision"], 3), round(v["recall"], 3), v["n"])
                                for c, v in mc["per_class"].items()}, "macro_f1", round(mc["macro_f1"], 3))
    print(f"Wrote {TEST_METRICS_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
