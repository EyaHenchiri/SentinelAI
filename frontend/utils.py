"""Pure helpers for the dashboard (no Streamlit, no network), tested in tests/test_frontend.py.

Owner: Person 2 (Full Stack).
Row numbers: the API uses 0-based `row`; everything shown to people starts at 1.
"""

from __future__ import annotations

import io
import re

import pandas as pd

ATTACK, NORMAL = "Attack", "Normal"
LABEL_BADGE = {ATTACK: "🔴 Attack", NORMAL: "🟢 Normal"}  # color + text, never color alone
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
    """One line per connection: Row (from 1), Label badge, Attack score, Risk score, key features."""
    table = pd.DataFrame(
        {
            "Row": [p["row"] + 1 for p in predictions],
            "Label": [LABEL_BADGE[p["label"]] for p in predictions],
            "Attack score": [float(p["attack_probability"]) for p in predictions],
            "Risk score": [int(p["risk_score"]) for p in predictions],
        }
    )
    if _aligned(predictions, features):
        for col in ("protocol_type", "service", "flag"):
            if col in features.columns:
                table[col] = features[col].astype(str).to_numpy()
    return table


def filter_and_sort(table: pd.DataFrame, label: str = "All", sort: str = "score") -> pd.DataFrame:
    """label: "All" | "Attack" | "Normal". sort: "score" (highest first) or "row"."""
    if label in (ATTACK, NORMAL):
        table = table[table["Label"] == LABEL_BADGE[label]]
    if sort == "score":
        table = table.sort_values(["Attack score", "Row"], ascending=[False, True])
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


# --- export -------------------------------------------------------------------


def sanitize_cell(value: object) -> object:
    """Prefix text that a spreadsheet would run as a formula (CSV/formula injection)."""
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def export_results_csv(predictions: list[dict], features: pd.DataFrame | None = None) -> bytes:
    """Results + uploaded features as UTF-8 CSV, safe to open in Excel."""
    out = pd.DataFrame(
        {
            "row_number": [p["row"] + 1 for p in predictions],
            "label": [p["label"] for p in predictions],
            "attack_score": [float(p["attack_probability"]) for p in predictions],
            "risk_score": [int(p["risk_score"]) for p in predictions],
        }
    )
    if _aligned(predictions, features):
        out = pd.concat([out, features.reset_index(drop=True)], axis=1)
    for col in out.columns:
        if out[col].dtype == object:
            out[col] = out[col].map(sanitize_cell)
    out.columns = [sanitize_cell(str(c)) for c in out.columns]
    return out.to_csv(index=False).encode("utf-8")
