"""Train and compare models on KDDTrain+ only.

Owner: Person 1 (AI/ML).
Run: python -m ml.train

Protocol (decided before looking at any test result):
1. Load KDDTrain+ (never KDDTest+ here); 80/20 split stratified by family, seed 42.
2. Fit each candidate Pipeline(preprocess + model) on the train split only.
3. Score the validation split. For each model, pick the threshold on a fixed grid
   that maximizes validation F1 subject to validation FPR <= FPR_CAP.
   Ties -> lower FPR, then closer to 0.5.
4. Selected model = highest validation F1 at its chosen threshold.
5. The selected pipeline is saved AS FITTED on the train split (no refit), so the
   validation-chosen threshold stays valid.

Writes: models/pipeline.joblib, models/pipeline_<name>.joblib (all candidates),
models/config.json, models/schema.json, models/validation_metrics.json,
models/manifest.json.
"""

import platform
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import sklearn
import xgboost
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from ml.metrics import apply_threshold, attack_scores, binary_metrics, family_recall
from ml.prepare_data import SCHEMA_PATH, build_schema, sha256, write_json
from ml.preprocessing import (
    MODELS_DIR,
    PROJECT_ROOT,
    RANDOM_STATE,
    TRAIN_FILE,
    build_preprocessor,
    load_raw,
    split_features_labels,
    split_train_validation,
)

PIPELINE_PATH = MODELS_DIR / "pipeline.joblib"
CONFIG_PATH = MODELS_DIR / "config.json"
VALIDATION_METRICS_PATH = MODELS_DIR / "validation_metrics.json"
MANIFEST_PATH = MODELS_DIR / "manifest.json"

FPR_CAP = 0.01  # at most 1% of normal traffic flagged on validation
THRESHOLD_GRID = [round(t, 2) for t in np.arange(0.05, 0.951, 0.05)]


def candidate_pipelines() -> dict[str, Pipeline]:
    """Unfitted candidate pipelines. Starting settings, not exhaustively tuned."""
    return {
        "logistic_regression": Pipeline([
            ("preprocess", build_preprocessor(scale_numeric=True)),
            ("model", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
        ]),
        "random_forest": Pipeline([
            ("preprocess", build_preprocessor(scale_numeric=False)),
            ("model", RandomForestClassifier(
                n_estimators=200, n_jobs=-1, random_state=RANDOM_STATE)),
        ]),
        "xgboost": Pipeline([
            ("preprocess", build_preprocessor(scale_numeric=False)),
            ("model", XGBClassifier(
                n_estimators=300, max_depth=6, learning_rate=0.1, tree_method="hist",
                n_jobs=-1, random_state=RANDOM_STATE, eval_metric="logloss")),
        ]),
    }


def choose_threshold(y_true, scores) -> tuple[float, list[dict]]:
    """Return (threshold, sweep) using the predeclared validation criterion."""
    sweep = []
    for t in THRESHOLD_GRID:
        m = binary_metrics(y_true, apply_threshold(scores, t))
        sweep.append({"threshold": t, "precision": m["precision"], "recall": m["recall"],
                      "f1": m["f1"], "false_positive_rate": m["false_positive_rate"]})
    feasible = [s for s in sweep if s["false_positive_rate"] <= FPR_CAP] or sweep
    best = max(feasible, key=lambda s: (s["f1"], -s["false_positive_rate"], -abs(s["threshold"] - 0.5)))
    return best["threshold"], sweep


def evaluate_candidate(name, pipe, X_train, y_train, X_val, y_val, fam_val) -> dict:
    t0 = time.perf_counter()
    pipe.fit(X_train, y_train)
    fit_s = time.perf_counter() - t0

    t0 = time.perf_counter()
    scores = attack_scores(pipe, X_val)
    predict_s = time.perf_counter() - t0

    at_default = binary_metrics(y_val, apply_threshold(scores, 0.5))
    threshold, sweep = choose_threshold(y_val, scores)
    pred = apply_threshold(scores, threshold)
    at_chosen = binary_metrics(y_val, pred)
    return {
        "model": name,
        "split": "validation",
        "threshold": threshold,
        **at_chosen,
        "family_recall": family_recall(fam_val, pred),
        "at_threshold_0.5": at_default,
        "threshold_sweep": sweep,
        "fit_seconds": round(fit_s, 2),
        "predict_seconds": round(predict_s, 3),
    }


def main() -> None:
    df = load_raw(TRAIN_FILE)
    train_df, val_df = split_train_validation(df)
    X_train, y_train, _ = split_features_labels(train_df)
    X_val, y_val, fam_val = split_features_labels(val_df)
    print(f"train={len(X_train)} validation={len(X_val)}  (KDDTest+ not loaded)")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    results, fitted = [], {}
    for name, pipe in candidate_pipelines().items():
        r = evaluate_candidate(name, pipe, X_train, y_train, X_val, y_val, fam_val)
        results.append(r)
        fitted[name] = pipe
        joblib.dump(pipe, MODELS_DIR / f"pipeline_{name}.joblib")
        print(f"{name:20s} thr={r['threshold']:.2f} acc={r['accuracy']:.4f} prec={r['precision']:.4f} "
              f"rec={r['recall']:.4f} f1={r['f1']:.4f} fpr={r['false_positive_rate']:.4f} "
              f"fit={r['fit_seconds']}s")

    best = max(results, key=lambda r: (r["f1"], -r["false_positive_rate"]))
    selected = best["model"]
    joblib.dump(fitted[selected], PIPELINE_PATH)
    trained_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    write_json(SCHEMA_PATH, build_schema(train_df))
    write_json(CONFIG_PATH, {
        "selected_model": selected,
        "threshold": best["threshold"],
        "trained_at": trained_at,
        "random_state": RANDOM_STATE,
        "multiclass_available": False,
    })
    write_json(VALIDATION_METRICS_PATH, {
        "split": "validation (20% of KDDTrain+, stratified by family, seed 42)",
        "selection_criterion": f"max validation F1 subject to FPR <= {FPR_CAP}, threshold grid 0.05..0.95",
        "selected_model": selected,
        "results": results,
    })
    write_json(MANIFEST_PATH, {
        "selected_model": selected,
        "pipeline_file": PIPELINE_PATH.name,
        "pipeline_sha256": sha256(PIPELINE_PATH),
        "threshold": best["threshold"],
        "positive_class": 1,
        "score_calibrated": False,
        "trained_at": trained_at,
        "training_data": {"file": TRAIN_FILE.name, "sha256": sha256(TRAIN_FILE),
                          "train_rows": len(X_train), "validation_rows": len(X_val)},
        "split": "train_test_split(test_size=0.2, stratify=family, random_state=42)",
        "selection_criterion": f"max validation F1 subject to FPR <= {FPR_CAP}",
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "xgboost": xgboost.__version__, "joblib": joblib.__version__,
                     "numpy": np.__version__},
        "command": "python -m ml.train",
    })
    print(f"Selected: {selected} (threshold {best['threshold']}) -> "
          f"{PIPELINE_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
