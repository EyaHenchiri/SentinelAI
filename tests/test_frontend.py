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
    assert table["Status"].tolist() == ["Normal", "Attack", "Attack"]  # words, no emoji
    assert table["protocol_type"].tolist() == features["protocol_type"].tolist()


def test_results_table_without_features():
    table = utils.build_results_table(make_predictions([0.2]))
    assert list(table.columns) == ["Row", "Status", "Detection score", "Risk score"]  # no Family column in v1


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


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


@pytest.mark.parametrize("status,kind", [(200, "ok"), (422, "invalid"), (413, "too_large"), (404, "not_found"),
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



# --- theme -------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["dark", "light"])
def test_every_text_colour_reaches_aa_on_every_background(mode):
    from frontend import theme
    p = theme.palette(mode)
    for fg in theme.TEXT_ROLES:
        for bg in theme.BACKGROUND_ROLES:
            assert theme.contrast(p[fg], p[bg]) >= 4.5, (mode, fg, bg)


def test_both_palettes_define_the_same_roles():
    from frontend import theme
    assert set(theme.PALETTES["dark"]) == set(theme.PALETTES["light"])
    assert theme.streamlit_theme("light")["theme.base"] == "light"
    assert theme.palette("unknown") == theme.PALETTES["dark"]


# --- scan overview -------------------------------------------------------------------------


def test_tape_points_keep_file_order_and_rows_from_one():
    preds = make_predictions([0.2, 0.9, 0.1])
    rows, scores, labels = utils.tape_points(list(reversed(preds)))
    assert rows == [1, 2, 3] and scores == [0.2, 0.9, 0.1] and labels == ["Normal", "Attack", "Normal"]


def test_tape_points_buckets_keep_every_bucket_maximum():
    scores = [0.1] * 10
    scores[7] = 0.95
    rows, got, labels = utils.tape_points(make_predictions(scores), max_points=5)
    assert len(rows) == 5
    assert 8 in rows and max(got) == 0.95 and labels[rows.index(8)] == "Attack"


def test_scan_finding_sentences():
    kpis = utils.compute_kpis({"total": 20, "normal": 10, "attack": 10})
    assert utils.scan_finding(kpis, "s.csv", 0.4) == ("10 of 20 connections in s.csv scored at or above the 0.4 "
                                                      "threshold (50.0 %).")
    calm = utils.compute_kpis({"total": 3, "normal": 3, "attack": 0})
    assert "all 3 look Normal" in utils.scan_finding(calm, "s.csv", 0.4)
    assert "no rows" in utils.scan_finding(utils.compute_kpis({"total": 0, "normal": 0, "attack": 0}), "e.csv", 0.4)


# --- history ------------------------------------------------------------------------------

HISTORY = [  # newest first, as GET /history returns it (test values)
    {"id": 3, "created_at": "2026-11-28T09:15:00Z", "filename": "c.csv", "total": 40, "attack": 10},
    {"id": 2, "created_at": "2026-11-28T08:00:00Z", "filename": "b.csv", "total": 0, "attack": 0},
    {"id": 1, "created_at": "2026-11-27T22:10:00Z", "filename": "a.csv", "total": 20, "attack": 10},
]


def test_history_table_keeps_order_and_computes_share():
    table = utils.history_table(HISTORY)
    assert table["Scan"].tolist() == [3, 2, 1]
    assert table["Date (UTC)"].tolist()[0] == "2026-11-28 09:15"
    assert table["Attack share"].tolist() == [25.0, 0.0, 50.0]
    assert utils.history_table([]).empty


def test_trend_points_run_oldest_to_newest():
    labels, shares = utils.trend_points(HISTORY)
    assert labels == ["#1", "#2", "#3"] and shares == [50.0, 0.0, 25.0]


def test_history_finding():
    assert "3 scans stored" in utils.history_finding(HISTORY)
    assert "c.csv" in utils.history_finding(HISTORY) and "(25.0 %)" in utils.history_finding(HISTORY)
    assert utils.history_finding([]).startswith("No scans yet")


def test_get_history_and_export(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(200, HISTORY))
    assert api.get_history().data == HISTORY

    class FileResponse(FakeResponse):
        content = b"%PDF-1.4"

    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FileResponse(200, {}))
    assert api.get_export(1, "pdf").content == b"%PDF-1.4"
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(404, {"detail": "Analysis 9 not found."}))
    assert api.get_export(9, "csv").kind == "not_found"


# --- stress test and finding ------------------------------------------------------------


def test_stress_metrics_only_when_present():
    assert utils.stress_metrics(FAKE_METRICS) is None
    m = utils.stress_metrics({"kddtest_21": {"recall": 0.5, "sample_count": 10}})
    assert m["recall"] == 0.5 and m["precision"] is None and m["sample_count"] == 10


def test_performance_finding():
    assert utils.performance_finding(FAKE_METRICS) == (
        "On KDDTest+, the frozen XGBoost catches 50.0 % of attacks and flags 2.00 % of normal connections by mistake.")
    assert "not been evaluated" in utils.performance_finding({"binary": {"recall": None}})



# --- hybrid detector: statuses, families, SHAP, mode (test values) ----------------------------


def hybrid_rows():
    """FAKE detector rows: 2 attacks (DoS, no family), 1 suspicious, 1 normal."""
    base = make_predictions([0.9, 0.95, 0.1, 0.05])
    extra = [
        {"status": "detected_attack", "attack_category": "DoS"},
        {"status": "detected_attack", "attack_category": None},
        {"status": "suspicious_unknown", "attack_category": None},
        {"status": "normal_activity", "attack_category": None},
    ]
    return [{**b, **e} for b, e in zip(base, extra)]


def test_status_of_follows_the_label_without_the_detector():
    assert utils.status_of({"label": "Attack"}) == "detected_attack"
    assert utils.status_of({"label": "Normal"}) == "normal_activity"
    assert utils.status_of({"label": "Normal", "status": "suspicious_unknown"}) == "suspicious_unknown"


def test_status_counts_add_up_and_suspicious_is_unknown_in_v1():
    assert utils.status_counts(hybrid_rows()) == {"attack": 2, "suspicious": 1, "normal": 1, "total": 4}
    v1 = utils.status_counts(make_predictions([0.9, 0.1]))
    assert v1["suspicious"] is None and v1["attack"] + v1["normal"] == v1["total"]


def test_results_table_shows_status_and_family_and_filters_suspicious():
    table = utils.build_results_table(hybrid_rows())
    assert table["Status"].tolist() == ["Attack", "Attack", "Suspicious", "Normal"]
    assert table["Family"].tolist() == ["DoS", "—", "—", "—"]
    assert utils.filter_and_sort(table, "Suspicious", "row")["Row"].tolist() == [3]
    assert utils.filter_and_sort(table, "Normal", "row")["Row"].tolist() == [4]


def test_tape_points_carry_the_status():
    assert utils.tape_points(hybrid_rows())[2] == ["Attack", "Attack", "Suspicious", "Normal"]


def test_family_counts_only_among_detected_attacks():
    assert utils.family_counts(hybrid_rows()) == [("DoS", 1), ("Not identified", 1)]
    assert utils.family_counts(make_predictions([0.9, 0.1])) == []  # v1: no families, no chart


def test_shap_items_sorted_and_tolerant():
    raw = [{"feature": "a", "value": 0.5}, {"feature": "b", "value": -2.0, "direction": "towards_normal",
           "feature_value": "tcp", "reason": "why"}, {"value": 1.0}, "junk"]
    items = utils.shap_items(raw)
    assert [i["feature"] for i in items] == ["b", "a"]
    assert items[1]["direction"] == "towards_attack" and items[1]["reason"] == ""
    assert items[0]["feature_value"] == "tcp"
    assert utils.shap_items(None) == []


def test_scan_finding_mentions_rows_to_review():
    kpis = utils.compute_kpis({"total": 18, "normal": 12, "attack": 6})
    assert utils.scan_finding(kpis, "d.csv", 0.4, 4).endswith("4 more look unusual and need review.")
    assert "need review" not in utils.scan_finding(kpis, "d.csv", 0.4, 0)


def test_mode_info_reads_health():
    assert utils.mode_info({"model_loaded": True, "model_mode": "hybrid"})[:2] == ("Hybrid", "ok")
    assert utils.mode_info({"model_loaded": True, "model_mode": "v1_only"})[0] == "v1 only"
    fb = utils.mode_info({"model_loaded": True, "model_mode": "v1_fallback", "model_error": "missing x"})
    assert fb == ("v1 fallback", "warn", "missing x")
    assert utils.mode_info({"model_loaded": False, "model_error": "bad hash"}) == ("Not loaded", "bad", "bad hash")
    assert utils.mode_info({"model_loaded": True})[0] == "v1"  # an older API without model_mode
    assert utils.source_text("both") == "XGBoost and Isolation Forest" and utils.source_text(None) == "—"


def test_v1_only_mode_does_not_claim_zero_suspicious():
    rows = [{**r, "novelty_enabled": False} for r in hybrid_rows() if r["status"] != "suspicious_unknown"]
    assert utils.status_counts(rows)["suspicious"] is None
    assert not utils.novelty_checked(rows) and utils.has_statuses(rows)
    assert utils.novelty_checked([{**r, "novelty_enabled": True} for r in hybrid_rows()])


# --- English / French interface (i18n) ----------------------------------------------------------

import re as _re
import string as _string

from frontend import i18n

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in _string.Formatter().parse(text) if name}


def test_every_key_has_english_and_french_with_the_same_placeholders():
    missing = [k for k, v in i18n.STRINGS.items() if set(v) != set(i18n.LANGS) or not all(v[l].strip() for l in i18n.LANGS)]
    assert missing == []
    different = [k for k, v in i18n.STRINGS.items() if _placeholders(v["en"]) != _placeholders(v["fr"])]
    assert different == []


def test_every_key_used_by_the_interface_exists():
    used = set()
    for path in [*FRONTEND.glob("*.py"), *(FRONTEND / "views").glob("*.py")]:
        used |= set(_re.findall(r"""\btr\(\s*["']([a-z0-9_.]+)["']""", path.read_text(encoding="utf-8")))
        used |= set(_re.findall(r"""i18n\.t\(\s*["']([a-z0-9_.]+)["']""", path.read_text(encoding="utf-8")))
    assert used, "no translated text found"
    assert sorted(used - set(i18n.STRINGS)) == []


def test_t_defaults_to_english_and_fails_loudly_on_unknown_keys():
    assert i18n.t("common.detection_score") == "Detection score"
    assert i18n.t("common.detection_score", "fr") == "Score de détection"
    assert i18n.t("status.suspicious_long", "fr") == "Activité inconnue suspecte – à vérifier"
    assert i18n.t("common.recommended_action", "fr") == "Action recommandée"
    assert i18n.t("common.attack_family", "fr") == "Famille d'attaque"
    assert i18n.t("status.attack", "fr") == "Attaque" and i18n.t("status.normal", "fr") == "Normal"
    assert i18n.t("mode.hybrid", "fr") == "Hybrid"  # standard technical term kept
    with pytest.raises(KeyError):
        i18n.t("no.such.key")


def test_findings_in_french():
    kpis = utils.compute_kpis({"total": 18, "normal": 12, "attack": 6})
    text = utils.scan_finding(kpis, "d.csv", 0.4, 4, "fr")
    assert text.startswith("6 connexions sur 18 dans d.csv") and text.endswith("sont à vérifier.")
    assert utils.history_finding(HISTORY, "fr").startswith("3 analyses enregistrées")
    assert utils.mode_info({"model_loaded": True, "model_mode": "v1_fallback"}, "fr")[0] == "Repli v1"
    assert utils.source_text("both", "fr") == "XGBoost et Isolation Forest"
    assert utils.fmt_pct(None, lang="fr") == "Pas encore calculé"



# --- demo datasets ---------------------------------------------------------------------------------

from frontend import demos


def test_every_demo_dataset_exists_and_has_text():
    for entry in demos.DEMO_DATASETS:
        if entry.get("generate") == "too_large":
            name, raw = demos.dataset_bytes(entry)
            assert len(raw) > 10 * 1024 * 1024, "the generated file must exceed the API's 10 MB limit"
        else:
            assert (demos.PROJECT_ROOT / entry["path"]).is_file(), entry["path"]
        for part in ("label", "desc"):
            assert f"demo.{entry['key']}.{part}" in i18n.STRINGS
