"""API tests. Every model used here is a FAKE test double, never the real pipeline.

The FAKE predictor returns fixed, known scores so labels, totals and thresholds can be
checked exactly. It is injected with prediction.set_model(); the API never uses it on its own.
"""

import json
import sqlite3
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier

from backend import prediction
from backend.main import MODEL_NOT_LOADED, app
from backend.prediction import ModelLoadError, build_model, load_model

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SCHEMA = json.loads((FIXTURES / "schema.json").read_text(encoding="utf-8"))
SAMPLE_BYTES = (FIXTURES / "sample.csv").read_bytes()
N_ROWS = 20

FAKE_THRESHOLD = 0.4
FAKE_CONFIG = {"selected_model": "FAKE-model", "threshold": FAKE_THRESHOLD}
# Known Attack scores for the 20 sample rows. Row 0 is exactly the threshold,
# row 1 is the largest float just below it.
FAKE_SCORES = np.array(
    [FAKE_THRESHOLD, np.nextafter(FAKE_THRESHOLD, 0.0), 0.0, 1.0, 0.95,
     0.1, 0.2, 0.3, 0.5, 0.6, 0.7, 0.8, 0.9, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65]
)
EXPECTED_LABELS = ["Attack" if s >= FAKE_THRESHOLD else "Normal" for s in FAKE_SCORES]

client = TestClient(app)


class FakePipeline:
    """FAKE predictor for tests only: returns FAKE_SCORES, it is not a model."""

    def __init__(self, classes=(0, 1)):
        self.classes_ = np.array(classes)
        self.calls = 0

    def predict_proba(self, X):
        self.calls += 1
        attack = FAKE_SCORES[: len(X)]
        column = {1: attack, 0: 1.0 - attack}
        return np.column_stack([column[c] for c in self.classes_])


def inject_fake(classes=(0, 1)) -> FakePipeline:
    fake = FakePipeline(classes)
    prediction.set_model(build_model(fake, FAKE_CONFIG, SCHEMA))
    return fake


def post_csv(raw: bytes, filename: str = "sample.csv"):
    return client.post("/predict", files={"file": (filename, raw, "text/csv")})


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Each test: own SQLite file, no model loaded before and after."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    prediction.set_model(None)
    yield
    prediction.set_model(None)


# --- /health ----------------------------------------------------------------


def test_health_returns_ok():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "version" in body
    assert isinstance(body["model_loaded"], bool)


def test_health_before_and_after_model_loaded():
    assert client.get("/health").json()["model_loaded"] is False
    inject_fake()
    assert client.get("/health").json()["model_loaded"] is True


# --- POST /predict ---------------------------------------------------------


def test_predict_valid_sample_returns_contract_response():
    inject_fake()
    resp = post_csv(SAMPLE_BYTES)
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"analysis_id", "model", "threshold", "summary", "predictions"}
    assert body["model"] == "FAKE-model"
    assert body["threshold"] == FAKE_THRESHOLD
    assert isinstance(body["analysis_id"], int)

    summary = body["summary"]
    assert summary == {
        "total": N_ROWS,
        "normal": EXPECTED_LABELS.count("Normal"),
        "attack": EXPECTED_LABELS.count("Attack"),
    }
    assert summary["normal"] + summary["attack"] == summary["total"]

    first = body["predictions"][0]
    assert set(first) == {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}
    assert first["attack_category"] is None and first["top_features"] is None


def test_rows_keep_input_order():
    inject_fake()
    predictions = post_csv(SAMPLE_BYTES).json()["predictions"]
    assert [p["row"] for p in predictions] == list(range(N_ROWS))
    assert [p["attack_probability"] for p in predictions] == FAKE_SCORES.tolist()
    assert [p["label"] for p in predictions] == EXPECTED_LABELS
    assert [p["risk_score"] for p in predictions] == [round(s * 100) for s in FAKE_SCORES]


def test_score_equal_to_threshold_is_attack_just_below_is_normal():
    inject_fake()
    row0, row1 = post_csv(SAMPLE_BYTES).json()["predictions"][:2]
    assert row0["attack_probability"] == FAKE_THRESHOLD and row0["label"] == "Attack"
    assert row1["attack_probability"] < FAKE_THRESHOLD and row1["label"] == "Normal"
    # Both display risk_score 40: the label uses the raw score, never the rounded one.
    assert row0["risk_score"] == row1["risk_score"] == 40


def test_classes_in_order_1_0_are_handled():
    inject_fake(classes=(1, 0))  # Attack is column 0 here
    predictions = post_csv(SAMPLE_BYTES).json()["predictions"]
    assert [p["attack_probability"] for p in predictions] == FAKE_SCORES.tolist()
    assert [p["label"] for p in predictions] == EXPECTED_LABELS


def test_predict_proba_called_once_per_upload():
    fake = inject_fake()
    post_csv(SAMPLE_BYTES)
    assert fake.calls == 1


def test_label_and_difficulty_columns_are_ignored():
    inject_fake()
    df = pd.read_csv(FIXTURES / "sample.csv", dtype=str, keep_default_na=False)
    df["label"], df["difficulty"] = "normal", "21"
    resp = post_csv(df.to_csv(index=False).encode("utf-8"))
    assert resp.status_code == 200
    assert resp.json()["summary"]["total"] == N_ROWS


def test_invalid_csv_returns_422_with_list_of_problems():
    inject_fake()
    df = pd.read_csv(FIXTURES / "sample.csv", dtype=str, keep_default_na=False).drop(columns=["src_bytes"])
    resp = post_csv(df.to_csv(index=False).encode("utf-8"))
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert isinstance(detail, list)
    assert any("'src_bytes'" in d for d in detail)


def test_empty_file_returns_422():
    inject_fake()
    resp = post_csv(b"")
    assert resp.status_code == 422
    assert resp.json() == {"detail": ["File is empty."]}


def test_file_too_large_returns_413(monkeypatch):
    inject_fake()
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")  # about 1 KB
    resp = post_csv(SAMPLE_BYTES)
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"]


def test_no_model_returns_503():
    resp = post_csv(SAMPLE_BYTES)
    assert resp.status_code == 503
    assert resp.json() == {"detail": MODEL_NOT_LOADED}


def test_analysis_summary_is_saved(tmp_path):
    inject_fake()
    first = post_csv(SAMPLE_BYTES, filename="first.csv").json()
    second = post_csv(SAMPLE_BYTES, filename="second.csv").json()
    assert second["analysis_id"] == first["analysis_id"] + 1

    with sqlite3.connect(tmp_path / "test.db") as conn:
        row = conn.execute(
            "SELECT filename, model, threshold, total, normal, attack FROM analyses WHERE id = ?",
            (second["analysis_id"],),
        ).fetchone()
    s = second["summary"]
    assert row == ("second.csv", "FAKE-model", FAKE_THRESHOLD, s["total"], s["normal"], s["attack"])


# --- model loader -----------------------------------------------------------


@pytest.mark.parametrize("threshold", [1.5, -0.1, "0.4", True, None])
def test_invalid_threshold_is_rejected(threshold):
    with pytest.raises(ModelLoadError, match="threshold"):
        build_model(FakePipeline(), {**FAKE_CONFIG, "threshold": threshold}, SCHEMA)


def test_pipeline_without_predict_proba_is_rejected():
    class NoProba:
        classes_ = np.array([0, 1])

    with pytest.raises(ModelLoadError, match="predict_proba"):
        build_model(NoProba(), FAKE_CONFIG, SCHEMA)


def test_pipeline_without_attack_class_is_rejected():
    with pytest.raises(ModelLoadError, match="classes_"):
        build_model(FakePipeline(classes=(0, 2)), FAKE_CONFIG, SCHEMA)


def test_missing_artifacts_do_not_crash_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))  # empty folder
    with pytest.raises(ModelLoadError, match="pipeline.joblib"):
        load_model()
    with TestClient(app) as c:  # runs the startup (lifespan) code
        assert c.get("/health").json()["model_loaded"] is False
        assert c.post("/predict", files={"file": ("s.csv", SAMPLE_BYTES)}).status_code == 503


def test_real_joblib_bundle_is_loaded_at_startup(tmp_path, monkeypatch):
    """FAKE bundle on disk: a sklearn DummyClassifier (not a trained IDS model)."""
    X = pd.read_csv(FIXTURES / "sample.csv")
    y = [0, 1] * (len(X) // 2)
    joblib.dump(DummyClassifier(strategy="prior").fit(X, y), tmp_path / "pipeline.joblib")
    (tmp_path / "config.json").write_text(json.dumps(FAKE_CONFIG), encoding="utf-8")
    (tmp_path / "schema.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))

    with TestClient(app) as c:
        assert c.get("/health").json()["model_loaded"] is True
        assert len(prediction.get_model().sha256) == 64
        body = c.post("/predict", files={"file": ("s.csv", SAMPLE_BYTES)}).json()
    assert body["summary"]["total"] == N_ROWS
    assert all(p["attack_probability"] == 0.5 for p in body["predictions"])  # prior of y


# --- GET /metrics -------------------------------------------------------------------
# FAKE metrics written to a temp folder: the numbers below are test values, not results.

FAKE_METRICS = {
    "evaluated_on": "KDDTest+",
    "selected_model": "FAKE-model",
    "binary": {"accuracy": 0.5, "precision": None, "recall": 0.25, "f1": None, "false_positive_rate": 0.1,
               "confusion_matrix": {"tn": 1, "fp": 2, "fn": 3, "tp": 4}},
    "comparison": [{"model": "FAKE-model", "split": "validation", "f1": None, "recall": None,
                    "false_positive_rate": None}],
}


def test_metrics_returns_file_contents_unchanged(tmp_path, monkeypatch):
    (tmp_path / "metrics.json").write_text(json.dumps(FAKE_METRICS), encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert resp.json() == FAKE_METRICS  # nulls stay null


def test_metrics_missing_file_returns_503(tmp_path, monkeypatch):
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    resp = client.get("/metrics")
    assert resp.status_code == 503
    assert "metrics.json is missing" in resp.json()["detail"]


@pytest.mark.parametrize("content", ["{not json", '{"f1": NaN}', "[1, 2]", ""])
def test_metrics_unreadable_file_returns_503(tmp_path, monkeypatch, content):
    (tmp_path / "metrics.json").write_text(content, encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    resp = client.get("/metrics")
    assert resp.status_code == 503
    assert "could not be read" in resp.json()["detail"]


def test_metrics_is_read_again_after_the_file_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    path = tmp_path / "metrics.json"
    path.write_text(json.dumps({"selected_model": "FAKE-a"}), encoding="utf-8")
    assert client.get("/metrics").json()["selected_model"] == "FAKE-a"
    path.write_text(json.dumps({"selected_model": "FAKE-b"}), encoding="utf-8")
    assert client.get("/metrics").json()["selected_model"] == "FAKE-b"


# --- GET /history and GET /export/{id} ---------------------------------------------------


def test_history_lists_analyses_newest_first_with_contract_fields():
    inject_fake()
    first = post_csv(SAMPLE_BYTES, "first.csv").json()["analysis_id"]
    second = post_csv(SAMPLE_BYTES, "second.csv").json()["analysis_id"]
    items = client.get("/history").json()
    assert [i["id"] for i in items] == [second, first]
    assert set(items[0]) == {"id", "created_at", "filename", "total", "attack"}
    assert items[0]["filename"] == "second.csv"
    assert items[0]["total"] == N_ROWS
    assert items[0]["attack"] == EXPECTED_LABELS.count("Attack")


def test_history_is_empty_before_any_scan():
    assert client.get("/history").json() == []


def test_predict_stores_every_row():
    inject_fake()
    analysis_id = post_csv(SAMPLE_BYTES).json()["analysis_id"]
    from backend import database
    rows = database.get_predictions(analysis_id)
    assert [r["row"] for r in rows] == list(range(N_ROWS))
    assert [r["label"] for r in rows] == EXPECTED_LABELS
    assert rows[3]["attack_probability"] == 1.0 and rows[3]["risk_score"] == 100


def test_export_csv_has_every_row_numbered_from_one():
    inject_fake()
    analysis_id = post_csv(SAMPLE_BYTES).json()["analysis_id"]
    resp = client.get(f"/export/{analysis_id}", params={"format": "csv"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert f"sentinelai_analysis_{analysis_id}.csv" in resp.headers["content-disposition"]
    lines = resp.text.strip().split("\n")
    assert lines[0] == "Row,Label,Status,Detection score,Risk score,Attack family,Recommended action"
    assert len(lines) == N_ROWS + 1
    # v1 scan: no status/family/action stored, so those cells stay empty (never invented)
    assert lines[1] == f"1,{EXPECTED_LABELS[0]},,{FAKE_SCORES[0]:.6f},{round(FAKE_SCORES[0] * 100)},,"
    assert lines[-1].startswith(f"{N_ROWS},")


def test_export_defaults_to_csv():
    inject_fake()
    analysis_id = post_csv(SAMPLE_BYTES).json()["analysis_id"]
    assert client.get(f"/export/{analysis_id}").headers["content-type"].startswith("text/csv")


def test_export_pdf_is_a_pdf_with_the_disclaimer():
    inject_fake()
    analysis_id = post_csv(SAMPLE_BYTES, "report.csv").json()["analysis_id"]
    resp = client.get(f"/export/{analysis_id}", params={"format": "pdf"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF")
    text = pdf_text(resp.content)
    assert "report.csv" in text and "not a calibrated probability" in text
    assert "Top 20 connections by Detection score" in text and "Attack score" not in text
    import re
    assert resp.content.count(b"/Type /Page") - resp.content.count(b"/Type /Pages") == 1  # 20 rows fit on one A4 page


def pdf_text(raw: bytes) -> str:
    """Text drawing commands of a PDF (its content streams, inflated with zlib from the stdlib)."""
    import re
    import zlib
    out = []
    for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        try:
            out.append(zlib.decompress(stream).decode("latin-1"))
        except zlib.error:
            out.append(stream.decode("latin-1"))
    return "\n".join(out)


@pytest.mark.parametrize("fmt", ["csv", "pdf"])
def test_export_unknown_id_returns_404(fmt):
    resp = client.get("/export/999999", params={"format": fmt})
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"]


def test_export_bad_format_returns_422():
    assert client.get("/export/1", params={"format": "xlsx"}).status_code == 422


def test_export_csv_neutralizes_formulas():
    from backend.export import analysis_csv, sanitize_cell
    assert sanitize_cell("=cmd()") == "'=cmd()"
    assert sanitize_cell("Attack") == "Attack"
    body = analysis_csv([{"row": 0, "label": "=HYPERLINK(1)", "attack_probability": 0.5, "risk_score": 50}])
    assert b"'=HYPERLINK(1)" in body


def test_old_database_without_sha_column_is_upgraded(tmp_path, monkeypatch):
    import sqlite3
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE analyses (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, "
                     "filename TEXT NOT NULL, model TEXT NOT NULL, threshold REAL NOT NULL, total INTEGER NOT NULL, "
                     "normal INTEGER NOT NULL, attack INTEGER NOT NULL)")
    monkeypatch.setenv("DB_PATH", str(db))
    from backend import database
    analysis_id = database.save_analysis("x.csv", "m", 0.4, 1, 1, 0, [], "a" * 64)
    assert database.get_analysis(analysis_id)["model_sha256"] == "a" * 64


# --- hybrid detector, modes and safety (Step 1) ------------------------------------------

REAL_MODELS = prediction.DEFAULT_MODELS_DIR
REAL_V1_READY = (REAL_MODELS / "pipeline.joblib").is_file() and (REAL_MODELS / "manifest.json").is_file()
needs_real_v1 = pytest.mark.skipif(not REAL_V1_READY, reason="models/pipeline.joblib not available")


class FakeDetector:
    """FAKE hybrid detector for tests: v1 labels from FAKE_SCORES plus fixed detector fields."""

    novelty_enabled = True

    def analyze(self, X, explain=False, max_explained=200):
        rows = []
        for i, score in enumerate(FAKE_SCORES[: len(X)]):
            attack = bool(score >= FAKE_THRESHOLD)
            rows.append({
                "row": i, "label": "Attack" if attack else "Normal", "attack_probability": float(score),
                "risk_score": int(round(score * 100)), "attack_category": "DoS" if attack else None,
                "top_features": [{"feature": "service", "value": 1.5, "direction": "towards_attack",
                                  "feature_value": "private", "reason": "FAKE reason"}] if attack else None,
                "status": "detected_attack" if attack else ("suspicious_unknown" if i == 2 else "normal_activity"),
                "status_label": "FAKE", "anomaly_score": 0.6 if i == 2 else 0.1, "anomaly_threshold": 0.55,
                "detection_source": "xgboost" if attack else ("isolation_forest" if i == 2 else None),
                "recommended_action": "FAKE action", "novelty_enabled": True,
            })
        return rows


def test_detector_fields_are_returned_not_dropped():
    fake = FakeDetector()
    prediction.set_model(build_model(FakePipeline(), FAKE_CONFIG, SCHEMA), detector=fake)
    body = post_csv(SAMPLE_BYTES).json()
    p = body["predictions"]
    assert [r["label"] for r in p] == EXPECTED_LABELS  # still the v1 decision
    assert p[0]["status"] == "detected_attack" and p[0]["attack_category"] == "DoS"
    assert p[0]["top_features"][0] == {"feature": "service", "value": 1.5, "direction": "towards_attack",
                                       "feature_value": "private", "reason": "FAKE reason"}
    assert p[2]["status"] == "suspicious_unknown" and p[2]["label"] == "Normal"
    assert p[2]["detection_source"] == "isolation_forest" and p[2]["anomaly_score"] == 0.6
    assert client.get("/health").json()["model_mode"] == "hybrid"


def test_v1_answer_keeps_exactly_the_contract_keys():
    inject_fake()
    first = post_csv(SAMPLE_BYTES).json()["predictions"][0]
    assert set(first) == {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}


def test_detector_label_must_follow_the_v1_threshold():
    class LyingDetector(FakeDetector):
        def analyze(self, X, explain=False, max_explained=200):
            rows = super().analyze(X)
            rows[0]["label"] = "Normal"  # score 0.4 >= 0.4 must be Attack
            return rows

    prediction.set_model(build_model(FakePipeline(), FAKE_CONFIG, SCHEMA), detector=LyingDetector())
    with pytest.raises(RuntimeError, match="v1 threshold"):
        prediction.predict(pd.read_csv(FIXTURES / "sample.csv"))


def test_health_has_mode_and_error_fields():
    body = client.get("/health").json()
    assert {"status", "version", "model_loaded", "model_mode", "model_error"} <= set(body)


def _copy_v2_manifests(dest: Path) -> None:
    for name in ("manifest.json", "novelty_config.json"):
        (dest / name).write_bytes((REAL_MODELS / "v2" / name).read_bytes())


@needs_real_v1
@pytest.mark.parametrize("novelty", ["1", "0"])
def test_absent_v2_file_falls_back_to_v1(tmp_path, monkeypatch, novelty):
    monkeypatch.setenv("SENTINEL_NOVELTY", novelty)
    _copy_v2_manifests(tmp_path)  # manifests only: every v2 .joblib is absent
    message = prediction.init_model(v2_dir=tmp_path)
    assert "missing in models/v2" in message
    health = client.get("/health").json()
    assert health["model_loaded"] is True and health["model_mode"] == "v1_fallback"
    assert "pipeline_multiclass.joblib" in health["model_error"]
    resp = post_csv(SAMPLE_BYTES)
    assert resp.status_code == 200
    first = resp.json()["predictions"][0]
    assert set(first) == {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}


@needs_real_v1
def test_wrong_v2_hash_loads_nothing_and_answers_503(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_NOVELTY", "1")
    _copy_v2_manifests(tmp_path)
    (tmp_path / "pipeline_multiclass.joblib").write_bytes(b"FAKE bytes, not the real model")
    prediction.init_model(v2_dir=tmp_path)
    health = client.get("/health").json()
    assert health["model_loaded"] is False and health["model_mode"] is None
    assert "SHA-256 does not match" in health["model_error"]
    resp = post_csv(SAMPLE_BYTES)
    assert resp.status_code == 503 and resp.json()["detail"] == MODEL_NOT_LOADED


def test_wrong_v1_hash_is_never_unpickled(tmp_path, monkeypatch):
    X = pd.read_csv(FIXTURES / "sample.csv")
    joblib.dump(DummyClassifier(strategy="prior").fit(X, [0, 1] * (len(X) // 2)), tmp_path / "pipeline.joblib")
    (tmp_path / "config.json").write_text(json.dumps(FAKE_CONFIG), encoding="utf-8")
    (tmp_path / "schema.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    (tmp_path / "manifest.json").write_text(json.dumps({"pipeline_sha256": "0" * 64}), encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(prediction.joblib, "load", lambda *a, **k: pytest.fail("joblib.load must not run"))
    prediction.init_model()
    health = client.get("/health").json()
    assert health["model_loaded"] is False and "does not match manifest.json" in health["model_error"]
    assert post_csv(SAMPLE_BYTES).status_code == 503


def test_models_dir_elsewhere_runs_v1_alone_and_says_why(tmp_path, monkeypatch):
    X = pd.read_csv(FIXTURES / "sample.csv")
    joblib.dump(DummyClassifier(strategy="prior").fit(X, [0, 1] * (len(X) // 2)), tmp_path / "pipeline.joblib")
    (tmp_path / "config.json").write_text(json.dumps(FAKE_CONFIG), encoding="utf-8")
    (tmp_path / "schema.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    message = prediction.init_model()
    assert message.startswith("WARNING") and "MODELS_DIR" in message
    health = client.get("/health").json()
    assert health["model_mode"] == "v1_fallback" and "only reads" in health["model_error"]


@needs_real_v1
def test_invalid_novelty_switch_loads_nothing(monkeypatch):
    monkeypatch.setenv("SENTINEL_NOVELTY", "maybe")
    prediction.init_model()
    health = client.get("/health").json()
    assert health["model_loaded"] is False and "SENTINEL_NOVELTY" in health["model_error"]



# --- exports with the hybrid detector's fields (Step 2) ------------------------------------


def test_hybrid_scan_exports_status_family_and_action():
    prediction.set_model(build_model(FakePipeline(), FAKE_CONFIG, SCHEMA), detector=FakeDetector())
    analysis_id = post_csv(SAMPLE_BYTES, "hybrid.csv").json()["analysis_id"]
    lines = client.get(f"/export/{analysis_id}", params={"format": "csv"}).text.strip().split("\n")
    assert lines[1] == f"1,Attack,Attack,{FAKE_SCORES[0]:.6f},40,DoS,FAKE action"
    assert lines[3].split(",")[:3] == ["3", "Normal", "Suspicious - needs review"]
    text = pdf_text(client.get(f"/export/{analysis_id}", params={"format": "pdf"}).content)
    for needed in ("Detection score", "Suspicious", "DoS", "FAKE action", "Hybrid", "not a calibrated probability"):
        assert needed in text, needed


def test_status_counts_split_suspicious_from_normal():
    from backend.export import status_counts
    analysis = {"total": 5, "attack": 2}
    rows = [{"status": s} for s in ("detected_attack", "detected_attack", "suspicious_unknown",
                                    "normal_activity", "normal_activity")]
    assert status_counts(analysis, rows) == {"attack": 2, "suspicious": 1, "normal": 2, "total": 5}
    assert status_counts(analysis, [{"status": None}] * 5)["suspicious"] is None  # v1 scan: unknown, not 0


def test_old_predictions_table_gets_the_new_columns(tmp_path, monkeypatch):
    import sqlite3
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE predictions (analysis_id INTEGER NOT NULL, row INTEGER NOT NULL, label TEXT NOT NULL, "
                     "attack_probability REAL NOT NULL, risk_score INTEGER NOT NULL, PRIMARY KEY (analysis_id, row))")
    monkeypatch.setenv("DB_PATH", str(db))
    from backend import database
    rows = [{"row": 0, "label": "Normal", "attack_probability": 0.1, "risk_score": 10, "status": "suspicious_unknown",
             "attack_category": None, "recommended_action": "Manual review"}]
    analysis_id = database.save_analysis("x.csv", "m", 0.4, 1, 1, 0, rows, None, "hybrid")
    stored = database.get_predictions(analysis_id)[0]
    assert stored["status"] == "suspicious_unknown" and stored["recommended_action"] == "Manual review"
    assert database.get_analysis(analysis_id)["model_mode"] == "hybrid"


# --- exports in French (optional lang parameter) -------------------------------------------------


def test_exports_follow_the_lang_parameter():
    prediction.set_model(build_model(FakePipeline(), FAKE_CONFIG, SCHEMA), detector=FakeDetector())
    analysis_id = post_csv(SAMPLE_BYTES, "fr.csv").json()["analysis_id"]
    csv_fr = client.get(f"/export/{analysis_id}", params={"format": "csv", "lang": "fr"})
    assert csv_fr.status_code == 200
    lines = csv_fr.content.decode("utf-8").strip().split(chr(10))
    assert lines[0] == "Ligne,Label,Statut,Score de détection,Score de risque,Famille d'attaque,Action recommandée"
    assert lines[1].startswith("1,Attaque,Attaque,") and "Activité inconnue suspecte - à vérifier" in lines[3]
    text = pdf_text(client.get(f"/export/{analysis_id}", params={"format": "pdf", "lang": "fr"}).content)
    for needed in ("Rapport de détection d'intrusion", "Score de détection", "Famille d'attaque",
                   "pas une probabilité calibrée"):
        assert needed in text, needed
    default = client.get(f"/export/{analysis_id}", params={"format": "csv"}).text  # no lang: English
    assert default.startswith("Row,Label,Status,Detection score")


def test_unknown_export_language_returns_422():
    assert client.get("/export/1", params={"format": "csv", "lang": "de"}).status_code == 422
