"""Final evaluation on KDDTest+.

Owner: Person 1 (AI/ML).
Run: python -m ml.evaluate  (after ml.train)

This is the ONLY place KDDTest+ is used. Run it once the model and threshold
are frozen. Never tune anything based on these results.

Writes models/metrics.json with REAL computed values only:
accuracy, precision, recall, f1, false_positive_rate, confusion_matrix.
"""


def false_positive_rate(tn: int, fp: int) -> float:
    """FPR = FP / (FP + TN). Returns 0.0 when there are no negatives."""
    denom = fp + tn
    return fp / denom if denom else 0.0


def main() -> None:
    # TODO(Person 1): load pipeline + config, predict on KDDTest+ with the
    # saved threshold, compute metrics, write models/metrics.json.
    raise NotImplementedError("TODO: implement evaluation")


if __name__ == "__main__":
    main()
