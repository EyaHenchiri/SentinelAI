"""Step 3 checks before the demo: the real API with the real models on data/demo_replay.csv.

Compares POST /predict with models/v2/demo_replay_expected.json (written by Person 1's
ml.demo_replay) in hybrid mode (SENTINEL_NOVELTY=1) and v1-only mode (SENTINEL_NOVELTY=0), and checks
the error cases. Skipped when the model files are not present. Nothing under ml/ or models/ is changed.

Note: the expected file holds SHAP for all 18 rows (ml.demo_replay calls the explainer on every row);
the API, through HybridDetector.analyze, explains the alerts only (Attack and Suspicious). So
top_features is compared on the alert rows, and is null on the Normal rows.
"""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import prediction
from backend.main import MODEL_NOT_LOADED, app

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "data" / "demo_replay.csv"
EXPECTED_PATH = ROOT / "models" / "v2" / "demo_replay_expected.json"
NEEDED = [ROOT / "models" / "pipeline.joblib", ROOT / "models" / "v2" / "novelty_iforest.joblib",
          ROOT / "models" / "v2" / "pipeline_multiclass.joblib", DEMO, EXPECTED_PATH]
SCORE_TOLERANCE = 1e-9  # same model, same input: scores must match to the last digits
ALERTS = ("detected_attack", "suspicious_unknown")

pytestmark = pytest.mark.skipif(not all(p.is_file() for p in NEEDED),
                                reason="real model files or demo replay not available")
client = TestClient(app)


def _scan(monkeypatch, novelty: str) -> tuple[dict, dict]:
    monkeypatch.setenv("SENTINEL_NOVELTY", novelty)
    monkeypatch.delenv("MODELS_DIR", raising=False)
    prediction.init_model()
    resp = client.post("/predict", files={"file": ("demo_replay.csv", DEMO.read_bytes(), "text/csv")})
    assert resp.status_code == 200, resp.text
    return resp.json(), client.get("/health").json()


@pytest.fixture(scope="module")
def expected() -> list[dict]:
    return json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))["rows"]


@pytest.fixture(autouse=True)
def own_database(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "demo.db"))
    yield
    prediction.set_model(None)


@pytest.fixture
def hybrid(monkeypatch):
    return _scan(monkeypatch, "1")


@pytest.fixture
def v1_only(monkeypatch):
    return _scan(monkeypatch, "0")


# --- 1. hybrid mode against the expected file ------------------------------------------------


def test_hybrid_matches_expected_file(hybrid, expected):
    body, health = hybrid
    got = body["predictions"]
    assert health["model_mode"] == "hybrid" and health["model_error"] is None
    assert len(got) == 18 == len(expected)
    assert [r["row"] for r in got] == list(range(18))
    for g, e in zip(got, expected):
        assert g["label"] == e["label"], g["row"]
        assert abs(g["attack_probability"] - e["attack_probability"]) <= SCORE_TOLERANCE, g["row"]
        assert g["risk_score"] == e["risk_score"], g["row"]
        for key in ("status", "attack_category", "detection_source", "recommended_action", "novelty_enabled"):
            assert g[key] == e[key], (g["row"], key)


def test_hybrid_has_exactly_four_suspicious_rows(hybrid, expected):
    got = hybrid[0]["predictions"]
    suspicious = [r["row"] for r in got if r["status"] == "suspicious_unknown"]
    assert len(suspicious) == 4
    assert suspicious == [r["row"] for r in expected if r["status"] == "suspicious_unknown"]
    assert all(got[i]["label"] == "Normal" for i in suspicious)  # suspicious never changes the v1 label


def test_hybrid_alerts_are_explained_with_reasons(hybrid, expected):
    got = hybrid[0]["predictions"]
    alerts = [g for g in got if g["status"] in ALERTS]
    assert len(alerts) == 10
    for g in alerts:
        e = expected[g["row"]]
        assert g["top_features"], g["row"]
        assert all(f["reason"] for f in g["top_features"]), g["row"]
        assert g["top_features"] == e["top_features"], g["row"]  # same features, values, directions, reasons
    assert all(g["top_features"] is None for g in got if g["status"] == "normal_activity")


# --- 2. v1-only mode ---------------------------------------------------------------------------


def test_v1_only_has_no_suspicious_row_and_same_labels_and_scores(monkeypatch):
    first, _ = _scan(monkeypatch, "1")
    second, health = _scan(monkeypatch, "0")
    assert health["model_mode"] == "v1_only"
    a, b = first["predictions"], second["predictions"]
    assert sum(r["status"] == "suspicious_unknown" for r in b) == 0
    assert all(r["novelty_enabled"] is False and r["anomaly_score"] is None for r in b)
    assert [r["label"] for r in a] == [r["label"] for r in b]
    assert [r["attack_probability"] for r in a] == [r["attack_probability"] for r in b]
    assert first["summary"] == second["summary"]


# --- 3. error cases ------------------------------------------------------------------------------


def _demo_lines() -> list[str]:
    return DEMO.read_text(encoding="utf-8").splitlines()


def test_renamed_column_returns_422(hybrid):
    lines = _demo_lines()
    lines[0] = lines[0].replace("src_bytes", "source_bytes", 1)
    resp = client.post("/predict", files={"file": ("renamed.csv", "\n".join(lines).encode(), "text/csv")})
    assert resp.status_code == 422
    assert any("src_bytes" in problem for problem in resp.json()["detail"])


def test_empty_file_returns_422(hybrid):
    resp = client.post("/predict", files={"file": ("empty.csv", b"", "text/csv")})
    assert resp.status_code == 422


def test_file_over_10_mb_returns_413(hybrid):
    lines = _demo_lines()
    body = ("\n".join(lines[1:]) + "\n").encode()
    raw = (lines[0] + "\n").encode() + body * (10 * 1024 * 1024 // len(body) + 2)
    assert len(raw) > 10 * 1024 * 1024
    resp = client.post("/predict", files={"file": ("big.csv", raw, "text/csv")})
    assert resp.status_code == 413


def test_missing_pipeline_returns_503_and_health_says_not_loaded(tmp_path, monkeypatch):
    for name in ("config.json", "schema.json", "manifest.json"):  # everything but pipeline.joblib
        (tmp_path / name).write_bytes((ROOT / "models" / name).read_bytes())
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    prediction.init_model()
    health = client.get("/health").json()
    assert health["model_loaded"] is False and "pipeline.joblib" in health["model_error"]
    resp = client.post("/predict", files={"file": ("demo_replay.csv", DEMO.read_bytes(), "text/csv")})
    assert resp.status_code == 503 and resp.json()["detail"] == MODEL_NOT_LOADED
