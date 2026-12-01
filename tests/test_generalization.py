"""Tests for ml/generalization.py (no dataset needed)."""
import numpy as np
import pandas as pd
import pytest

from ml.generalization import (chart_rows, clopper_pearson, family_summary, fold_split,
                               held_out_mask, rate)


def _df():
    labels = ["normal"] * 6 + ["neptune"] * 3 + ["smurf"] * 2 + ["satan"] * 2 + ["rootkit"]
    return pd.DataFrame({"label": labels, "x": range(len(labels))})


def test_clopper_pearson_known_values():
    lo, hi = clopper_pearson(0, 10)
    assert lo == 0.0 and hi == pytest.approx(0.3085, abs=1e-3)
    lo, hi = clopper_pearson(10, 10)
    assert hi == 1.0 and lo == pytest.approx(0.6915, abs=1e-3)
    assert clopper_pearson(0, 0) is None


def test_rate_counts():
    r = rate(np.array([1, 0, 1, 1]))
    assert r["detected"] == 3 and r["n"] == 4 and r["rate"] == 0.75
    assert r["ci95"][0] <= 0.75 <= r["ci95"][1]


def test_loao_fold_removes_only_that_type_from_fitting():
    full = _df()
    train = full.iloc[::1]  # pretend everything is in train
    fit, held = fold_split(train, full, "neptune", "loao")
    assert "neptune" not in set(fit["label"])
    assert "smurf" in set(fit["label"])  # same family (DoS) stays
    assert set(held["label"]) == {"neptune"} and len(held) == 3
    assert not set(fit.index) & set(held.index)


def test_lofo_fold_removes_whole_family():
    full = _df()
    fit, held = fold_split(full, full, "DoS", "lofo")
    assert not {"neptune", "smurf"} & set(fit["label"])
    assert set(held["label"]) == {"neptune", "smurf"}
    assert not set(fit.index) & set(held.index)


def test_held_out_rows_from_validation_never_enter_fit():
    full = _df()
    train = full.drop(index=[7])  # row 7 (neptune) is in "validation"
    fit, held = fold_split(train, full, "neptune", "loao")
    assert 7 in held.index and 7 not in fit.index


def test_invalid_kind_raises():
    with pytest.raises(ValueError):
        held_out_mask(_df(), "neptune", "loso")


def test_family_summary_pools_counts():
    rows = [
        {"held_out": "neptune", "family": "DoS", "detection": rate(np.array([1, 1, 0, 0]))},
        {"held_out": "smurf", "family": "DoS", "detection": rate(np.array([1, 1]))},
    ]
    s = family_summary(rows)["DoS"]
    assert s["types"] == 2 and s["pooled"]["detected"] == 4 and s["pooled"]["n"] == 6
    assert s["macro_mean_rate"] == pytest.approx(0.75)
    chart = chart_rows(rows, {"neptune": rate(np.array([1]))})
    assert chart[0]["seen_detection_rate"] == 1.0 and chart[1]["seen_n"] == 0
