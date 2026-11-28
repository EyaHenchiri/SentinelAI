"""Tests for ml/detector.py."""
import pandas as pd
import pytest

from ml.detector import ACTIONS, detection_source, row_decision
from ml.preprocessing import MODELS_DIR, PROJECT_ROOT

CONTRACT_KEYS = {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}


def test_detection_source():
    assert detection_source(True, True) == "both"
    assert detection_source(True, False) == "xgboost"
    assert detection_source(False, True) == "isolation_forest"
    assert detection_source(False, False) is None


def test_detected_attack_shows_family_and_action():
    d = row_decision(True, False, "DoS")
    assert d["status"] == "detected_attack" and d["attack_category"] == "DoS"
    assert d["recommended_action"] == ACTIONS["DoS"]


def test_attack_with_normal_family_is_not_contradicted():
    d = row_decision(True, False, "normal")
    assert d["status"] == "detected_attack" and d["attack_category"] is None
    assert d["recommended_action"] == ACTIONS["attack_unknown_family"]


def test_suspicious_never_gets_a_family():
    d = row_decision(False, True, "R2L")
    assert d["status"] == "suspicious_unknown" and d["attack_category"] is None
    assert d["detection_source"] == "isolation_forest"
    assert "Not confirmed" in d["recommended_action"]


def test_normal_activity():
    d = row_decision(False, False, "DoS")
    assert d["status"] == "normal_activity" and d["attack_category"] is None


def test_real_detector_on_sample_is_backward_compatible():
    needed = [MODELS_DIR / "pipeline.joblib", MODELS_DIR / "v2" / "novelty_iforest.joblib",
              MODELS_DIR / "v2" / "pipeline_multiclass.joblib"]
    if not all(p.exists() for p in needed):
        pytest.skip("trained artifacts not available")
    from ml.detector import HybridDetector
    from ml.preprocessing import validate_features

    X = validate_features(pd.read_csv(PROJECT_ROOT / "data" / "sample.csv"))
    rows = HybridDetector().analyze(X, explain=True)
    assert len(rows) == len(X) and [r["row"] for r in rows] == list(range(len(X)))
    for r in rows:
        assert CONTRACT_KEYS <= set(r)
        assert (r["label"] == "Attack") == (r["status"] == "detected_attack")
        assert 0 <= r["risk_score"] <= 100
        if r["status"] != "normal_activity":
            assert r["top_features"] and len(r["top_features"]) == 5
