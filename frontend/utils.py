"""Pure helpers for the dashboard (no Streamlit, no network), tested in tests/test_frontend.py.

Owner: Person 2 (Full Stack).
Row numbers: the API uses 0-based `row`; everything shown to people starts at 1.
"""

from __future__ import annotations

import io
import math
import re

import pandas as pd

try:  # imported as frontend.utils (tests) or as utils (Streamlit runs frontend/ as the script folder)
    from . import i18n
except ImportError:
    import i18n

ATTACK, NORMAL = "Attack", "Normal"

# The hybrid detector's three statuses. Without it (v1 fallback) a row's status follows its label.
DETECTED, SUSPICIOUS, NORMAL_ACTIVITY = "detected_attack", "suspicious_unknown", "normal_activity"
STATUS_SHORT = {DETECTED: "Attack", SUSPICIOUS: "Suspicious", NORMAL_ACTIVITY: "Normal"}
SUSPICIOUS_TEXT = "Suspicious unknown activity \u2013 needs review"

IGNORED_COLUMNS = ("label", "difficulty")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

# Standard NSL-KDD feature groups (KDD Cup 99 documentation), for the connection inspector.
FEATURE_GROUPS: dict[str, list[str]] = {
    "Basic connection": [
        "duration", "protocol_type", "service", "flag", "src_bytes", "dst_bytes",
        "land", "wrong_fragment", "urgent",
    ],
    "Content": [
        "hot", "num_failed_logins", "logged_in", "num_compromised", "root_shell",
        "su_attempted", "num_root", "num_file_creations", "num_shells",
        "num_access_files", "num_outbound_cmds", "is_host_login", "is_guest_login",
    ],
    "Traffic (time-based, 2 s window)": [
        "count", "srv_count", "serror_rate", "srv_serror_rate", "rerror_rate",
        "srv_rerror_rate", "same_srv_rate", "diff_srv_rate", "srv_diff_host_rate",
    ],
    "Host-based (last 100 connections)": [
        "dst_host_count", "dst_host_srv_count", "dst_host_same_srv_rate",
        "dst_host_diff_srv_rate", "dst_host_same_src_port_rate",
        "dst_host_srv_diff_host_rate", "dst_host_serror_rate",
        "dst_host_srv_serror_rate", "dst_host_rerror_rate", "dst_host_srv_rerror_rate",
    ],
}


# --- KPIs ---------------------------------------------------------------------


def compute_kpis(summary: dict) -> dict:
    """Total / Normal / Attack from the API summary, plus the share of Attack rows in %."""
    total, normal, attack = int(summary["total"]), int(summary["normal"]), int(summary["attack"])
    return {
        "total": total,
        "normal": normal,
        "attack": attack,
        "attack_pct": (100.0 * attack / total) if total else 0.0,
    }


# --- uploaded features --------------------------------------------------------


def parse_features(raw_bytes: bytes) -> pd.DataFrame:
    """Read the uploaded CSV for display only (the API already validated it).

    Index = API `row` (0-based). label/difficulty are dropped: the dashboard shows what the model saw.
    """
    df = pd.read_csv(io.BytesIO(raw_bytes), encoding="utf-8-sig")
    return df.drop(columns=[c for c in IGNORED_COLUMNS if c in df.columns]).reset_index(drop=True)


def _aligned(predictions: list[dict], features: pd.DataFrame | None) -> bool:
    return features is not None and len(features) == len(predictions)


# --- results table ------------------------------------------------------------


def build_results_table(predictions: list[dict], features: pd.DataFrame | None = None) -> pd.DataFrame:
    """One line per connection: Row (from 1), Status, Detection score, Risk score, family, key features."""
    table = pd.DataFrame(
        {
            "Row": [p["row"] + 1 for p in predictions],
            "Status": [STATUS_SHORT[status_of(p)] for p in predictions],  # the word itself: no colour-only cue
            "Detection score": [float(p["attack_probability"]) for p in predictions],
            "Risk score": [int(p["risk_score"]) for p in predictions],
        }
    )
    if any(p.get("attack_category") for p in predictions):
        table["Family"] = [p.get("attack_category") or "\u2014" for p in predictions]
    if _aligned(predictions, features):
        for col in ("protocol_type", "service", "flag"):
            if col in features.columns:
                table[col] = features[col].astype(str).to_numpy()
    return table


def filter_and_sort(table: pd.DataFrame, label: str = "All", sort: str = "score") -> pd.DataFrame:
    """label: "All" | "Attack" | "Suspicious" | "Normal". sort: "score" (highest first) or "row"."""
    if label in STATUS_SHORT.values():
        table = table[table["Status"] == label]
    if sort == "score":
        table = table.sort_values(["Detection score", "Row"], ascending=[False, True])
    else:
        table = table.sort_values("Row")
    return table.reset_index(drop=True)


# --- attack surface -----------------------------------------------------------


def attack_surface(
    predictions: list[dict], features: pd.DataFrame | None, column: str, top: int = 8
) -> pd.DataFrame:
    """Most frequent values of `column` among rows classified Attack. Columns: value, count."""
    empty = pd.DataFrame({"value": pd.Series(dtype=str), "count": pd.Series(dtype=int)})
    if not _aligned(predictions, features) or column not in features.columns:
        return empty
    attack_rows = [p["row"] for p in predictions if p["label"] == ATTACK]
    if not attack_rows:
        return empty
    counts = features.loc[attack_rows, column].astype(str).value_counts().head(top)
    return pd.DataFrame({"value": counts.index.to_list(), "count": counts.to_list()})


# --- connection inspector -----------------------------------------------------


def group_features(row: dict) -> dict[str, list[tuple[str, object]]]:
    """Split one connection's features into readable groups; unknown names go to "Other"."""
    groups: dict[str, list[tuple[str, object]]] = {}
    known = set()
    for group, names in FEATURE_GROUPS.items():
        items = [(n, row[n]) for n in names if n in row]
        known.update(names)
        if items:
            groups[group] = items
    other = [(n, v) for n, v in row.items() if n not in known]
    if other:
        groups["Other"] = other
    return groups


def normal_baseline(predictions: list[dict], features: pd.DataFrame | None, exclude_row: int) -> pd.DataFrame:
    """Uploaded features of the rows classified Normal, without the inspected row."""
    if not _aligned(predictions, features):
        return pd.DataFrame()
    rows = [p["row"] for p in predictions if p["label"] == NORMAL and p["row"] != exclude_row]
    return features.loc[rows]


def unusual_features(row: dict, baseline: pd.DataFrame, min_rows: int = 5, lang: str = "en") -> dict[str, str]:
    """Features of one connection that differ from the Normal rows of the same file.

    Numbers: outside median +/- 3 robust deviations (1.4826 x MAD), or simply != median when
    the Normal rows all share one value. Text: a value no Normal row has. This is a data
    comparison for the reader, not a model explanation. Returns {feature: reason}.
    """
    if len(baseline) < min_rows:
        return {}
    flags: dict[str, str] = {}
    for name, value in row.items():
        if name not in baseline.columns:
            continue
        col = baseline[name]
        if pd.api.types.is_numeric_dtype(col) and not pd.api.types.is_bool_dtype(col):
            try:
                x = float(value)
            except (TypeError, ValueError):
                continue
            med = float(col.median())
            spread = 1.4826 * float((col - med).abs().median())
            if (spread == 0 and x != med) or (spread > 0 and abs(x - med) > 3 * spread):
                flags[name] = i18n.t("insp.normal_median", lang, value=f"{med:g}")
        elif str(value) not in set(col.astype(str)):
            flags[name] = i18n.t("insp.not_seen", lang)
    return flags


# --- AI performance (GET /metrics) ---------------------------------------------

NOT_COMPUTED = "Not computed yet"
MODEL_NAMES = {"logistic_regression": "Logistic Regression", "random_forest": "Random Forest", "xgboost": "XGBoost"}
FAMILY_ORDER = ("DoS", "Probe", "R2L", "U2R")
METRIC_KEYS = ("accuracy", "precision", "recall", "f1", "false_positive_rate")


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fmt_pct(value: object, digits: int = 1, lang: str = "en") -> str:
    """0.7991 -> '79.9 %'. null or anything not a number -> 'Not computed yet' (never a made-up value)."""
    return f"{value * 100:.{digits}f} %" if is_number(value) else i18n.t("common.not_computed", lang)


def fmt_count(value: object) -> str:
    return f"{int(value):,}" if is_number(value) else NOT_COMPUTED


def model_display_name(name: object) -> str:
    return MODEL_NAMES.get(str(name), str(name))


def short_sha(sha: object) -> str | None:
    """'31e336d9...527bf' for display; None if not a 64-char hex string."""
    s = str(sha or "")
    if len(s) != 64 or any(c not in "0123456789abcdef" for c in s.lower()):
        return None
    return f"{s[:8]}…{s[-5:]}"


def validation_comparison(metrics: dict) -> list[dict]:
    """Candidate models on the validation split (the selection data), selected model flagged."""
    selected = metrics.get("selected_model")
    rows = []
    for item in metrics.get("comparison") or []:
        if not isinstance(item, dict) or item.get("split") != "validation":
            continue
        rows.append({
            "model": item.get("model"),
            "name": model_display_name(item.get("model")),
            "threshold": item.get("threshold"),
            "f1": item.get("f1"),
            "recall": item.get("recall"),
            "false_positive_rate": item.get("false_positive_rate"),
            "selected": item.get("model") == selected,
        })
    return rows


def binary_metrics(metrics: dict) -> dict:
    """Final test metrics; missing keys come back as None."""
    binary = metrics.get("binary") or {}
    out = {k: binary.get(k) for k in METRIC_KEYS}
    out["sample_count"] = binary.get("sample_count")
    return out


def confusion_cells(metrics: dict) -> dict[str, int] | None:
    """{'tn','fp','fn','tp'} as ints, or None if any cell is missing/null."""
    cm = (metrics.get("binary") or {}).get("confusion_matrix") or {}
    cells = {k: cm.get(k) for k in ("tn", "fp", "fn", "tp")}
    if not all(is_number(v) for v in cells.values()):
        return None
    return {k: int(v) for k, v in cells.items()}


def family_recall(metrics: dict) -> list[dict]:
    """Detection recall per attack family (DoS, Probe, R2L, U2R first). Empty if absent."""
    fam = (metrics.get("binary") or {}).get("family_recall") or metrics.get("family_recall") or {}
    if not isinstance(fam, dict):
        return []
    names = [f for f in FAMILY_ORDER if f in fam] + [f for f in fam if f not in FAMILY_ORDER]
    out = []
    for name in names:
        item = fam[name] if isinstance(fam[name], dict) else {"recall": fam[name]}
        out.append({"family": name, "recall": item.get("recall"), "support": item.get("support")})
    return out


def model_mismatch(metrics: dict, last_response: dict | None, lang: str = "en") -> str | None:
    """Warn when the last scan used another model/threshold than the one these metrics describe."""
    if not last_response:
        return None
    m_model, m_thr = metrics.get("selected_model"), metrics.get("threshold")
    r_model, r_thr = last_response.get("model"), last_response.get("threshold")
    if m_model is not None and r_model is not None and m_model != r_model:
        return i18n.t("perf.mismatch.model", lang, scan=r_model, metrics=m_model)
    if is_number(m_thr) and is_number(r_thr) and abs(float(m_thr) - float(r_thr)) > 1e-9:
        return i18n.t("perf.mismatch.threshold", lang, scan=f"{r_thr:g}", metrics=f"{m_thr:g}")
    return None


# --- errors -------------------------------------------------------------------

_ROWS_RE = re.compile(r"at rows (\d+(?:, \d+)*)")


def humanize_errors(detail: object) -> list[str]:
    """Turn an API `detail` into display lines; row numbers are shifted to start at 1."""
    if detail is None:
        return []
    items = detail if isinstance(detail, list) else [detail]
    lines = []
    for item in items:
        if isinstance(item, dict):  # FastAPI's own 422 (e.g. no file field)
            loc = ".".join(str(x) for x in item.get("loc", []) if x != "body")
            item = f"{loc}: {item.get('msg', '')}".strip(": ")
        text = str(item)
        text = _ROWS_RE.sub(
            lambda m: "at rows " + ", ".join(str(int(n) + 1) for n in re.findall(r"\d+", m.group(1))),
            text,
        )
        lines.append(text)
    return lines


# --- scan overview -----------------------------------------------------------------


def tape_points(predictions: list[dict], max_points: int = 1500) -> tuple[list[int], list[float], list[str]]:
    """Rows (from 1), scores and labels for the connection tape, in file order.

    Above max_points rows, each bucket of consecutive rows keeps its highest-scoring row, so no
    Attack row can disappear from the picture. The third list holds the status ("Attack",
    "Suspicious", "Normal").
    """
    ordered = sorted(predictions, key=lambda p: p["row"])
    if len(ordered) > max_points:
        size = math.ceil(len(ordered) / max_points)
        ordered = [max(ordered[i : i + size], key=lambda p: p["attack_probability"])
                   for i in range(0, len(ordered), size)]
    return ([p["row"] + 1 for p in ordered], [float(p["attack_probability"]) for p in ordered],
            [STATUS_SHORT[status_of(p)] for p in ordered])


def scan_finding(kpis: dict, filename: str, threshold: float, suspicious: int | None = None,
                 lang: str = "en") -> str:
    """One plain sentence that answers the Scan screen's question."""
    total, attack = kpis["total"], kpis["attack"]
    review = i18n.t("scan.finding.review", lang, n=f"{suspicious:,}") if suspicious else ""
    if total == 0:
        return i18n.t("scan.finding.empty", lang, file=filename)
    if attack == 0:
        if suspicious:
            return i18n.t("scan.finding.none_review", lang, file=filename, threshold=f"{threshold:g}") + review
        return i18n.t("scan.finding.none", lang, file=filename, threshold=f"{threshold:g}", total=f"{total:,}")
    return i18n.t("scan.finding.attacks", lang, attack=f"{attack:,}", total=f"{total:,}", file=filename,
                  threshold=f"{threshold:g}", pct=f"{kpis['attack_pct']:.1f}") + review


# --- history (GET /history) -----------------------------------------------------------


def history_table(items: list[dict]) -> pd.DataFrame:
    """Newest first, as the API returns it. Attack share computed from the two counts shown."""
    rows = []
    for it in items:
        total, attack = int(it["total"]), int(it["attack"])
        rows.append({
            "Scan": int(it["id"]),
            "Date (UTC)": str(it["created_at"]).replace("T", " ").replace("Z", "")[:16],
            "File": str(it["filename"]),
            "Connections": total,
            "Attack": attack,
            "Attack share": round(100.0 * attack / total, 1) if total else 0.0,
        })
    columns = ["Scan", "Date (UTC)", "File", "Connections", "Attack", "Attack share"]
    return pd.DataFrame(rows, columns=columns)


def trend_points(items: list[dict]) -> tuple[list[str], list[float]]:
    """Oldest to newest: '#id' labels and the share of Attack rows in %."""
    ordered = sorted(items, key=lambda it: int(it["id"]))
    shares = [100.0 * int(it["attack"]) / int(it["total"]) if int(it["total"]) else 0.0 for it in ordered]
    return [f"#{int(it['id'])}" for it in ordered], shares


def history_finding(items: list[dict], lang: str = "en") -> str:
    if not items:
        return i18n.t("hist.finding.none", lang)
    latest = items[0]
    total, attack = int(latest["total"]), int(latest["attack"])
    share = 100.0 * attack / total if total else 0.0
    key = "hist.finding_one" if len(items) == 1 else "hist.finding"
    return i18n.t(key, lang, n=f"{len(items):,}", file=latest["filename"], attack=f"{attack:,}",
                  total=f"{total:,}", pct=f"{share:.1f}")


# --- stress test (KDDTest-21) -----------------------------------------------------------


def stress_metrics(metrics: dict) -> dict | None:
    """KDDTest-21 metrics if metrics.json has them, else None. Missing keys come back as None."""
    block = metrics.get("kddtest_21")
    if not isinstance(block, dict):
        return None
    out = {k: block.get(k) for k in METRIC_KEYS}
    out["sample_count"] = block.get("sample_count")
    return out


def performance_finding(metrics: dict, lang: str = "en") -> str:
    b = binary_metrics(metrics)
    model = model_display_name(metrics.get("selected_model", "the model"))
    if not (is_number(b["recall"]) and is_number(b["false_positive_rate"])):
        return i18n.t("perf.not_evaluated", lang, model=model)
    return i18n.t("perf.finding", lang, model=model, recall=fmt_pct(b["recall"]),
                  fpr=fmt_pct(b["false_positive_rate"], 2))



# --- hybrid detector (statuses, families, SHAP, mode) ----------------------------------------


def status_of(p: dict) -> str:
    """The row's status. Rows without one (v1 fallback) follow the v1 label: never invented."""
    status = p.get("status")
    if status in STATUS_SHORT:
        return status
    return DETECTED if p.get("label") == ATTACK else NORMAL_ACTIVITY


def has_statuses(predictions: list[dict]) -> bool:
    """True when the hybrid detector answered (rows carry a status)."""
    return any(p.get("status") in STATUS_SHORT for p in predictions)


def novelty_checked(predictions: list[dict]) -> bool:
    """True only when the novelty detector looked at the rows (hybrid mode). In v1 only mode the rows
    have statuses but novelty_enabled is False, so "0 suspicious" would be a claim nobody checked."""
    return has_statuses(predictions) and not any(p.get("novelty_enabled") is False for p in predictions)


def status_counts(predictions: list[dict]) -> dict:
    """Attack / Suspicious / Normal counts; they add up to total.

    suspicious is None when the novelty detector did not run (v1 only, v1 fallback): unknown, not 0.
    """
    counts = {DETECTED: 0, SUSPICIOUS: 0, NORMAL_ACTIVITY: 0}
    for p in predictions:
        counts[status_of(p)] += 1
    return {"attack": counts[DETECTED], "suspicious": counts[SUSPICIOUS] if novelty_checked(predictions) else None,
            "normal": counts[NORMAL_ACTIVITY], "total": len(predictions)}


def family_counts(predictions: list[dict]) -> list[tuple[str, int]]:
    """Families among the detected attacks (DoS, Probe, R2L, U2R first), plus "Not identified".

    Empty when no row carries a family (v1 fallback): the chart is then not shown.
    """
    attacks = [p for p in predictions if status_of(p) == DETECTED]
    if not any(p.get("attack_category") for p in attacks):
        return []
    counts: dict[str, int] = {}
    for p in attacks:
        name = p.get("attack_category") or "Not identified"
        counts[name] = counts.get(name, 0) + 1
    known = [f for f in FAMILY_ORDER if f in counts]
    others = sorted(f for f in counts if f not in FAMILY_ORDER and f != "Not identified")
    tail = ["Not identified"] if "Not identified" in counts else []
    return [(f, counts[f]) for f in known + others + tail]


def shap_items(top_features: object, limit: int = 5) -> list[dict]:
    """SHAP contributions ready to draw, largest first. Tolerates missing optional keys."""
    if not isinstance(top_features, list):
        return []
    items = []
    for f in top_features:
        if not isinstance(f, dict) or not is_number(f.get("value")) or not f.get("feature"):
            continue
        value = float(f["value"])
        direction = f.get("direction")
        if direction not in ("towards_attack", "towards_normal"):
            direction = "towards_attack" if value >= 0 else "towards_normal"
        items.append({"feature": str(f["feature"]), "value": value, "direction": direction,
                      "feature_value": f.get("feature_value"), "reason": f.get("reason") or ""})
    return sorted(items, key=lambda i: -abs(i["value"]))[:limit]


def source_text(source: object, lang: str = "en") -> str:
    key = f"source.{source}"
    return i18n.t(key, lang) if source and key in i18n.STRINGS else "\u2014"


def mode_info(health: dict | None, lang: str = "en") -> tuple[str, str, str | None]:
    """(text, kind, reason) for the active model mode read from /health.

    kind: ok | neutral | warn | bad. reason is /health's model_error (or None), as the API wrote it.
    """
    if not health:
        return i18n.t("mode.unknown", lang), "neutral", None
    error = health.get("model_error")
    if not health.get("model_loaded"):
        return i18n.t("mode.not_loaded", lang), "bad", error
    mode = health.get("model_mode")
    kind = {"hybrid": "ok", "v1_only": "neutral", "v1_fallback": "warn"}.get(mode, "neutral")
    text = i18n.t(f"mode.{mode}", lang) if mode in ("hybrid", "v1_only", "v1_fallback") else i18n.t("mode.v1", lang)
    return text, kind, error
