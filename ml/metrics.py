"""Binary metrics shared by ml/train.py (validation) and ml/evaluate.py (test).

Positive class = 1 = Attack. Decision rule everywhere: score >= threshold -> Attack.
Zero-division convention: a ratio with an empty denominator is reported as 0.0.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix

ATTACK = 1


def attack_scores(pipeline, X: pd.DataFrame) -> np.ndarray:
    """Attack score in [0, 1], using classes_ to find the Attack column (never assume order)."""
    classes = list(pipeline.classes_)
    return pipeline.predict_proba(X)[:, classes.index(ATTACK)]


def apply_threshold(scores: np.ndarray, threshold: float) -> np.ndarray:
    """score >= threshold -> 1 (Attack), else 0 (Normal)."""
    return (np.asarray(scores) >= threshold).astype(int)


def _ratio(num: int, den: int) -> float:
    return num / den if den else 0.0


def false_positive_rate(tn: int, fp: int) -> float:
    """FPR = FP / (FP + TN). Returns 0.0 when there are no negatives."""
    return _ratio(fp, fp + tn)


def binary_metrics(y_true, y_pred) -> dict:
    """Accuracy, precision, recall, F1, FPR and confusion matrix (labels=[0, 1])."""
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel())
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    return {
        "accuracy": _ratio(tp + tn, tn + fp + fn + tp),
        "precision": precision,
        "recall": recall,
        "f1": _ratio(2 * precision * recall, precision + recall),
        "false_positive_rate": false_positive_rate(tn, fp),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "sample_count": tn + fp + fn + tp,
    }


def family_recall(families: pd.Series, y_pred) -> dict:
    """Per attack family: fraction of genuine attacks of that family flagged as Attack.

    This is binary detection rate per family, not multiclass accuracy.
    """
    fam = pd.Series(np.asarray(families))
    pred = pd.Series(np.asarray(y_pred))
    out = {}
    for name in sorted(fam.unique()):
        if name == "normal":
            continue
        mask = fam == name
        out[name] = {"recall": float(pred[mask].mean()), "support": int(mask.sum())}
    return out
