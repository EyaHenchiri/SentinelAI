"""Tests for ml/explain.py."""
import numpy as np
import pandas as pd
import pytest

from ml.explain import (FEATURE_TEXT, aggregate_to_original, original_feature, reason_text,
                        top_contributions)
from ml.preprocessing import FEATURE_COLUMNS, MODELS_DIR, PROJECT_ROOT


def test_original_feature_mapping():
    assert original_feature("cat__service_http") == "service"
    assert original_feature("cat__protocol_type_tcp") == "protocol_type"
    assert original_feature("cat__flag_S0") == "flag"
    assert original_feature("num__src_bytes") == "src_bytes"
    with pytest.raises(ValueError):
        original_feature("cat__unknown_x")


def test_every_feature_has_security_text():
    assert set(FEATURE_TEXT) == set(FEATURE_COLUMNS)


def test_aggregate_sums_one_hot_columns():
    names = ["cat__service_http", "cat__service_ftp"] + [f"num__{c}" for c in FEATURE_COLUMNS
                                                         if c not in ("protocol_type", "service", "flag")]
    names += ["cat__protocol_type_tcp", "cat__flag_SF"]
    values = np.ones((2, len(names)))
    values[:, 0], values[:, 1] = 0.5, -0.2
    agg = aggregate_to_original(values, names)
    assert list(agg.columns) == FEATURE_COLUMNS
    assert agg["service"].tolist() == pytest.approx([0.3, 0.3])
    assert agg.to_numpy().sum() == pytest.approx(values.sum())  # additivity preserved


def test_reason_direction_and_top_order():
    assert "towards Attack" in reason_text("serror_rate", 1.0, 0.8)
    assert "towards Normal" in reason_text("serror_rate", 0.0, -0.8)
    shap_row = pd.Series({"a": 0.1, "b": -2.0, "c": 1.0})
    vals = pd.Series({"a": 1, "b": 2, "c": 3})
    import ml.explain as ex
    old = ex.FEATURE_TEXT
    ex.FEATURE_TEXT = {k: ("m", "c") for k in "abc"}
    try:
        top = top_contributions(shap_row, vals, top_k=2)
    finally:
        ex.FEATURE_TEXT = old
    assert [t["feature"] for t in top] == ["b", "c"]
    assert top[0]["direction"] == "towards_normal" and top[1]["direction"] == "towards_attack"
    assert {"feature", "value"} <= set(top[0])  # contract keys kept


def test_real_explanations_are_additive():
    if not (MODELS_DIR / "pipeline.joblib").exists():
        pytest.skip("frozen v1 pipeline not available")
    from ml.explain import V1Explainer
    from ml.preprocessing import validate_features

    explainer = V1Explainer()
    X = validate_features(pd.read_csv(PROJECT_ROOT / "data" / "sample.csv"))
    contrib = explainer._shap(X)
    rows = explainer.explain_rows(X, top_k=5)
    assert len(rows) == len(X) and all(len(r["top_features"]) == 5 for r in rows)
    for i, r in enumerate(rows):
        margin = explainer.base_value + contrib.iloc[i].sum()
        score = 1 / (1 + np.exp(-margin))
        assert score == pytest.approx(r["attack_score"], abs=1e-4)
