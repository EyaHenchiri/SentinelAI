"""Final evaluation on KDDTest+ (and optional KDDTest-21).

Owner: Person 1 (AI/ML).
Run: python -m ml.evaluate  (after ml.train)

This is the ONLY place KDDTest+ is used. Run it once the model and threshold
are frozen. Never tune anything based on these results.

The selected model and threshold come from models/config.json (chosen on
validation). Other candidates are also scored on the test set at THEIR
validation-chosen thresholds, for reporting only.

Writes models/metrics.json with REAL computed values only.
"""

import json
from datetime import datetime, timezone

import joblib

from ml.metrics import (  # noqa: F401  (false_positive_rate re-exported for tests)
    apply_threshold,
    attack_scores,
    binary_metrics,
    false_positive_rate,
    family_recall,
)
from ml.prepare_data import sha256, write_json
from ml.preprocessing import (
    MODELS_DIR,
    PROJECT_ROOT,
    TEST21_FILE,
    TEST_FILE,
    load_raw,
    split_features_labels,
)
from ml.train import CONFIG_PATH, PIPELINE_PATH, VALIDATION_METRICS_PATH

METRICS_PATH = MODELS_DIR / "metrics.json"


def evaluate_pipeline(pipeline, threshold: float, df) -> dict:
    """Metrics of a fitted pipeline on a labeled raw DataFrame at a fixed threshold."""
    X, y, families = split_features_labels(df)
    pred = apply_threshold(attack_scores(pipeline, X), threshold)
    return {**binary_metrics(y, pred), "threshold": threshold,
            "family_recall": family_recall(families, pred)}


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text())
    validation = json.loads(VALIDATION_METRICS_PATH.read_text())
    selected, threshold = config["selected_model"], config["threshold"]
    pipeline = joblib.load(PIPELINE_PATH)

    test_df = load_raw(TEST_FILE)
    binary = evaluate_pipeline(pipeline, threshold, test_df)

    test21 = None
    if TEST21_FILE.exists():
        test21 = evaluate_pipeline(pipeline, threshold, load_raw(TEST21_FILE))

    comparison = []
    for r in validation["results"]:
        keys = ["accuracy", "precision", "recall", "f1", "false_positive_rate"]
        comparison.append({"model": r["model"], "split": "validation", "threshold": r["threshold"],
                           **{k: r[k] for k in keys}})
        cand = joblib.load(MODELS_DIR / f"pipeline_{r['model']}.joblib")
        t = evaluate_pipeline(cand, r["threshold"], test_df)
        comparison.append({"model": r["model"], "split": "test", "threshold": r["threshold"],
                           **{k: t[k] for k in keys}})

    write_json(METRICS_PATH, {
        "evaluated_on": TEST_FILE.stem,
        "selected_model": selected,
        "threshold": threshold,
        "binary": binary,
        "kddtest_21": test21,
        "comparison": comparison,
        "note": "Model and threshold were selected on validation before this evaluation. "
                "Test rows for other candidates are for reporting only.",
        "evaluated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "test_file_sha256": sha256(TEST_FILE),
        "pipeline_sha256": sha256(PIPELINE_PATH),
    })
    b = binary
    print(f"{TEST_FILE.name} [{selected} @ {threshold}] acc={b['accuracy']:.4f} prec={b['precision']:.4f} "
          f"rec={b['recall']:.4f} f1={b['f1']:.4f} fpr={b['false_positive_rate']:.4f} cm={b['confusion_matrix']}")
    if test21:
        print(f"KDDTest-21: acc={test21['accuracy']:.4f} rec={test21['recall']:.4f} f1={test21['f1']:.4f}")
    print(f"Wrote {METRICS_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
