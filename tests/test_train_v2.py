"""Unit tests for ml/train_v2.py helpers (no dataset needed)."""
import numpy as np
import pandas as pd
import pytest

from ml.train_v2 import (CLASS_TO_ID, bootstrap_ci, encode_families, family_weights,
                         mcnemar_exact, per_family_detection)


def _fam():
    return pd.Series(["normal"] * 100 + ["DoS"] * 25 + ["Probe"] * 16 + ["R2L"] * 4 + ["U2R"] * 1)


def test_family_weights_normal_is_one_and_rare_is_heavier():
    w = family_weights(_fam())
    assert w["normal"] == pytest.approx(1.0)
    assert w["U2R"] == pytest.approx(10.0)  # sqrt(100 / 1)
    assert w["U2R"] > w["R2L"] > w["Probe"] > w["DoS"] > w["normal"]


def test_family_weights_rejects_missing_family():
    with pytest.raises(ValueError):
        family_weights(pd.Series(["normal", "DoS"]))


def test_encode_families_fixed_order_and_unknown_raises():
    assert CLASS_TO_ID["normal"] == 0
    assert list(encode_families(pd.Series(["normal", "U2R", "DoS"]))) == [0, 4, 1]
    with pytest.raises(ValueError):
        encode_families(pd.Series(["normal", "alien"]))


def test_per_family_detection_counts():
    fam = pd.Series(["normal", "DoS", "DoS", "U2R"])
    out = per_family_detection(fam, np.array([0, 1, 0, 1]))
    assert out["DoS"] == {"recall": 0.5, "n": 2}
    assert out["U2R"] == {"recall": 1.0, "n": 1}
    assert out["R2L"] == {"recall": None, "n": 0}


def test_mcnemar_identical_models_not_significant():
    y = np.array([0, 1, 1, 0, 1])
    r = mcnemar_exact(y, y, y)
    assert r["p_value"] == 1.0 and not r["significant_at_0.05"]


def test_bootstrap_ci_brackets_point_estimate():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 2000)
    pred = np.where(rng.random(2000) < 0.9, y, 1 - y)
    fam = pd.Series(np.where(y == 1, "DoS", "normal"))
    ci = bootstrap_ci(y, pred, fam, n_boot=200)
    recall = pred[y == 1].mean()
    assert ci["recall"]["low"] <= recall <= ci["recall"]["high"]
