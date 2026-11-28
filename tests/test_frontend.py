"""Tests for the dashboard's pure helpers (frontend/utils.py) and API client (frontend/api.py).

Predictions here are hand-written test data in the contract format, not model output.
"""

import io
from pathlib import Path

import pandas as pd
import pytest
import requests

from frontend import api, utils

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAMPLE_BYTES = (FIXTURES / "sample.csv").read_bytes()


def make_predictions(scores, threshold=0.4):
    return [
        {"row": i, "label": "Attack" if s >= threshold else "Normal", "attack_probability": s,
         "risk_score": round(s * 100), "attack_category": None, "top_features": None}
        for i, s in enumerate(scores)
    ]


# --- KPIs -------------------------------------------------------------------------


def test_compute_kpis():
    assert utils.compute_kpis({"total": 20, "normal": 15, "attack": 5}) == {
        "total": 20, "normal": 15, "attack": 5, "attack_pct": 25.0,
    }


def test_compute_kpis_with_zero_rows_does_not_divide_by_zero():
    assert utils.compute_kpis({"total": 0, "normal": 0, "attack": 0})["attack_pct"] == 0.0


# --- uploaded features ------------------------------------------------------------


def test_parse_features_drops_label_and_difficulty_and_handles_bom():
    df = pd.read_csv(io.BytesIO(SAMPLE_BYTES))
    df["label"], df["difficulty"] = "normal", 21
    raw = b"\xef\xbb\xbf" + df.to_csv(index=False).encode("utf-8")
    parsed = utils.parse_features(raw)
    assert "label" not in parsed.columns and "difficulty" not in parsed.columns
    assert parsed.columns[0] == "duration"
    assert list(parsed.index) == list(range(20))


# --- results table ----------------------------------------------------------------


def test_results_table_numbers_rows_from_one_and_joins_features():
    features = utils.parse_features(SAMPLE_BYTES).head(3)
    table = utils.build_results_table(make_predictions([0.1, 0.9, 0.4]), features)
    assert table["Row"].tolist() == [1, 2, 3]
    assert table["Label"].tolist() == ["🟢 Normal", "🔴 Attack", "🔴 Attack"]
    assert table["protocol_type"].tolist() == features["protocol_type"].tolist()


def test_results_table_without_features():
    table = utils.build_results_table(make_predictions([0.2]))
    assert list(table.columns) == ["Row", "Label", "Attack score", "Risk score"]


def test_filter_and_sort():
    table = utils.build_results_table(make_predictions([0.1, 0.9, 0.5, 0.3]))
    assert utils.filter_and_sort(table, "All", "score")["Row"].tolist() == [2, 3, 4, 1]
    assert utils.filter_and_sort(table, "Attack", "score")["Row"].tolist() == [2, 3]
    assert utils.filter_and_sort(table, "Normal", "row")["Row"].tolist() == [1, 4]


# --- attack surface ---------------------------------------------------------------


def test_attack_surface_counts_only_attack_rows():
    features = pd.DataFrame({"service": ["http", "private", "private", "ftp", "http"]})
    preds = make_predictions([0.9, 0.9, 0.8, 0.1, 0.1])  # rows 0-2 Attack
    surface = utils.attack_surface(preds, features, "service")
    assert surface.to_dict("list") == {"value": ["private", "http"], "count": [2, 1]}


def test_attack_surface_empty_when_no_attack_or_misaligned():
    features = pd.DataFrame({"service": ["http", "ftp"]})
    assert utils.attack_surface(make_predictions([0.1, 0.2]), features, "service").empty
    assert utils.attack_surface(make_predictions([0.9]), features, "service").empty  # 1 prediction, 2 rows


# --- connection inspector ---------------------------------------------------------


def test_group_features_covers_all_41_sample_columns():
    row = utils.parse_features(SAMPLE_BYTES).iloc[0].to_dict()
    groups = utils.group_features(row)
    assert "Other" not in groups
    assert sum(len(items) for items in groups.values()) == 41


def test_group_features_puts_unknown_names_in_other():
    groups = utils.group_features({"duration": 0, "mystery": 1})
    assert groups["Other"] == [("mystery", 1)]


# --- errors -----------------------------------------------------------------------


def test_humanize_errors_shifts_rows_to_start_at_one():
    detail = [
        "Column 'duration': must be >= 0 at rows 0, 1, 2, 3, 4 (+3 more).",
        "Missing columns (1): 'src_bytes'.",
    ]
    assert utils.humanize_errors(detail) == [
        "Column 'duration': must be >= 0 at rows 1, 2, 3, 4, 5 (+3 more).",
        "Missing columns (1): 'src_bytes'.",
    ]


def test_humanize_errors_handles_string_and_fastapi_dicts():
    assert utils.humanize_errors("File is too large.") == ["File is too large."]
    assert utils.humanize_errors([{"loc": ["body", "file"], "msg": "Field required"}]) == ["file: Field required"]
    assert utils.humanize_errors(None) == []


# --- export -----------------------------------------------------------------------


@pytest.mark.parametrize("value", ["=1+1", "+cmd", "-2+3", "@SUM(A1)", "\tx"])
def test_sanitize_cell_neutralizes_formulas(value):
    assert utils.sanitize_cell(value) == "'" + value


def test_sanitize_cell_leaves_safe_values():
    assert utils.sanitize_cell("http") == "http"
    assert utils.sanitize_cell(-5) == -5  # numbers are not text


def test_export_results_csv():
    features = pd.DataFrame({"service": ["=HYPERLINK(\"x\")", "http"], "src_bytes": [-1, 10]})
    out = pd.read_csv(io.BytesIO(utils.export_results_csv(make_predictions([0.9, 0.1]), features)))
    assert out["row_number"].tolist() == [1, 2]
    assert out["label"].tolist() == ["Attack", "Normal"]
    assert out["service"].tolist() == ["'=HYPERLINK(\"x\")", "http"]
    assert out["src_bytes"].tolist() == [-1, 10]


# --- API client -------------------------------------------------------------------


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


@pytest.mark.parametrize("status,kind", [(200, "ok"), (422, "invalid"), (413, "too_large"),
                                         (503, "no_model"), (500, "error")])
def test_classify_response(status, kind):
    result = api.classify_response(status, FakeResponse(status, {"detail": "x"}))
    assert result.kind == kind


def test_api_url_is_configurable(monkeypatch):
    monkeypatch.setenv("API_URL", "http://example.test:9000/")
    assert api.api_url() == "http://example.test:9000"


def test_offline_api_is_reported(monkeypatch):
    def refuse(*args, **kwargs):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(api.requests, "post", refuse)
    monkeypatch.setattr(api.requests, "get", refuse)
    assert api.post_predict("s.csv", b"x").kind == "offline"
    assert api.get_health().kind == "offline"
    assert api.get_metrics().kind == "offline"


def test_get_metrics_maps_503_to_no_model(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(503, {"detail": "missing"}))
    result = api.get_metrics()
    assert (result.kind, result.detail) == ("no_model", "missing")


# --- AI performance helpers ----------------------------------------------------------
# FAKE metrics in the contract shape: test values only, not real results.

FAKE_METRICS = {
    "selected_model": "xgboost",
    "threshold": 0.4,
    "binary": {
        "accuracy": 0.8, "precision": None, "recall": 0.5, "f1": 0.6, "false_positive_rate": 0.02,
        "confusion_matrix": {"tn": 90, "fp": 10, "fn": 50, "tp": 50},
        "sample_count": 200,
        "family_recall": {"U2R": {"recall": 0.1, "support": 4}, "DoS": {"recall": 0.9, "support": 30},
                          "Extra": {"recall": None, "support": 1}},
    },
    "comparison": [
        {"model": "logistic_regression", "split": "validation", "threshold": 0.7, "f1": 0.9, "recall": 0.8,
         "false_positive_rate": 0.01},
        {"model": "xgboost", "split": "validation", "threshold": 0.4, "f1": 0.99, "recall": None,
         "false_positive_rate": 0.001},
        {"model": "xgboost", "split": "test", "threshold": 0.4, "f1": 0.6},
    ],
}


@pytest.mark.parametrize("value,expected", [(0.7991, "79.9 %"), (0, "0.0 %"), (None, "Not computed yet"),
                                            ("0.5", "Not computed yet"), (float("nan"), "Not computed yet"),
                                            (True, "Not computed yet")])
def test_fmt_pct_never_invents_a_number(value, expected):
    assert utils.fmt_pct(value) == expected


def test_validation_comparison_keeps_validation_rows_and_flags_selected():
    rows = utils.validation_comparison(FAKE_METRICS)
    assert [r["model"] for r in rows] == ["logistic_regression", "xgboost"]
    assert [r["selected"] for r in rows] == [False, True]
    assert rows[1]["name"] == "XGBoost" and rows[1]["recall"] is None


def test_binary_metrics_and_confusion_cells():
    b = utils.binary_metrics(FAKE_METRICS)
    assert b["precision"] is None and b["accuracy"] == 0.8 and b["sample_count"] == 200
    assert utils.confusion_cells(FAKE_METRICS) == {"tn": 90, "fp": 10, "fn": 50, "tp": 50}


def test_confusion_cells_none_when_a_cell_is_null():
    m = {"binary": {"confusion_matrix": {"tn": 1, "fp": None, "fn": 3, "tp": 4}}}
    assert utils.confusion_cells(m) is None
    assert utils.confusion_cells({}) is None


def test_family_recall_orders_known_families_first():
    fams = utils.family_recall(FAKE_METRICS)
    assert [f["family"] for f in fams] == ["DoS", "U2R", "Extra"]
    assert fams[2]["recall"] is None
    assert utils.family_recall({"binary": {}}) == []


def test_model_mismatch():
    assert utils.model_mismatch(FAKE_METRICS, None) is None
    assert utils.model_mismatch(FAKE_METRICS, {"model": "xgboost", "threshold": 0.4}) is None
    assert "model" in utils.model_mismatch(FAKE_METRICS, {"model": "random_forest", "threshold": 0.4})
    assert "threshold" in utils.model_mismatch(FAKE_METRICS, {"model": "xgboost", "threshold": 0.5})


def test_short_sha():
    sha = "31e336d9976833bbf43be5d428ab5cdee9f8d49f2b695dfab250a44615b527bf"
    assert utils.short_sha(sha) == "31e336d9…527bf"
    assert utils.short_sha("abc") is None and utils.short_sha(None) is None


def test_gauge_band():
    bands = [(5.0, "low", "g"), (25.0, "mid", "a"), (100.0, "high", "r")]
    assert utils.gauge_band(0, bands)[1] == "low"
    assert utils.gauge_band(5, bands)[1] == "mid"
    assert utils.gauge_band(100, bands)[1] == "high"


# --- inspector: unusual values vs Normal rows ------------------------------------------


def test_unusual_features_flags_values_far_from_normal_rows():
    baseline = pd.DataFrame({
        "src_bytes": [100, 110, 120, 105, 115, 108],
        "urgent": [0, 0, 0, 0, 0, 0],
        "service": ["http", "http", "smtp", "http", "http", "smtp"],
    })
    row = {"src_bytes": 112, "urgent": 1, "service": "private"}
    flags = utils.unusual_features(row, baseline)
    assert set(flags) == {"urgent", "service"}  # 112 is inside the Normal spread
    assert flags["urgent"] == "Normal median 0"
    assert utils.unusual_features({"src_bytes": 5000}, baseline) == {"src_bytes": "Normal median 109"}


def test_unusual_features_needs_enough_normal_rows():
    baseline = pd.DataFrame({"urgent": [0, 0, 0]})
    assert utils.unusual_features({"urgent": 9}, baseline) == {}


def test_normal_baseline_excludes_attack_rows_and_the_inspected_row():
    preds = make_predictions([0.1, 0.9, 0.2, 0.3])
    feats = pd.DataFrame({"x": [10, 20, 30, 40]})
    assert utils.normal_baseline(preds, feats, exclude_row=2)["x"].tolist() == [10, 40]
    assert utils.normal_baseline(preds, None, exclude_row=0).empty
