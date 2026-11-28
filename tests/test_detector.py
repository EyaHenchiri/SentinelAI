"""Tests for ml/detector.py."""
import pandas as pd
import pytest

from ml.detector import ACTIONS, NOVELTY_ENV, detection_source, novelty_enabled_from_env, row_decision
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


@pytest.mark.parametrize("value,expected", [("1", True), ("0", False), ("true", True),
                                            ("OFF", False), (None, True)])
def test_novelty_switch_parsing(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv(NOVELTY_ENV, raising=False)
    else:
        monkeypatch.setenv(NOVELTY_ENV, value)
    assert novelty_enabled_from_env() is expected


def test_novelty_switch_rejects_garbage(monkeypatch):
    monkeypatch.setenv(NOVELTY_ENV, "maybe")
    with pytest.raises(ValueError, match=NOVELTY_ENV):
        novelty_enabled_from_env()


def _artifacts_ready():
    return all(p.exists() for p in [MODELS_DIR / "pipeline.joblib",
                                    MODELS_DIR / "v2" / "novelty_iforest.joblib",
                                    MODELS_DIR / "v2" / "pipeline_multiclass.joblib"])


def test_switch_both_modes_on_demo_replay(monkeypatch):
    demo = PROJECT_ROOT / "data" / "demo_replay.csv"
    if not _artifacts_ready() or not demo.exists():
        pytest.skip("trained artifacts or demo file not available")
    from ml.detector import HybridDetector
    from ml.preprocessing import validate_features

    X = validate_features(pd.read_csv(demo))
    monkeypatch.setenv(NOVELTY_ENV, "1")
    hybrid = HybridDetector()
    on = hybrid.analyze(X)
    monkeypatch.setenv(NOVELTY_ENV, "0")
    v1_only = HybridDetector()
    off = v1_only.analyze(X)

    assert hybrid.novelty_enabled and hybrid.iforest is not None
    assert not v1_only.novelty_enabled and v1_only.iforest is None  # IForest not even loaded
    assert any(r["status"] == "suspicious_unknown" for r in on)
    assert not any(r["status"] == "suspicious_unknown" for r in off)
    assert all(r["anomaly_score"] is None and r["detection_source"] in (None, "xgboost") for r in off)
    # v1 decision and contract fields are identical in both modes
    for a, b in zip(on, off):
        assert a["label"] == b["label"] and a["attack_probability"] == b["attack_probability"]
        assert CONTRACT_KEYS <= set(b)


def test_real_detector_on_sample_is_backward_compatible():
    if not _artifacts_ready():
        pytest.skip("trained artifacts not available")
    from ml.detector import HybridDetector
    from ml.preprocessing import validate_features

    X = validate_features(pd.read_csv(PROJECT_ROOT / "data" / "sample.csv"))
    rows = HybridDetector(novelty=True).analyze(X, explain=True)
    assert len(rows) == len(X) and [r["row"] for r in rows] == list(range(len(X)))
    for r in rows:
        assert CONTRACT_KEYS <= set(r)
        assert (r["label"] == "Attack") == (r["status"] == "detected_attack")
        assert 0 <= r["risk_score"] <= 100
        if r["status"] != "normal_activity":
            assert r["top_features"] and len(r["top_features"]) == 5
