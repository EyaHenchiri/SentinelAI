"""SentinelAI dashboard: entry point, navigation, sidebar and hero header.

Owner: Person 2 (Full Stack).
Run from the project root: streamlit run frontend/app.py
API address: env var API_URL (default http://127.0.0.1:8000). The dashboard only talks to the API.
"""

from html import escape

import streamlit as st

import data
import styles as ui
import utils
from views import about, performance, scan

st.set_page_config(page_title="SentinelAI", page_icon=":material/shield:", layout="wide")
ui.inject_css()
st.logo(ui.logo_svg(), size="large")


def _last_response() -> dict | None:
    return (st.session_state.get("scan") or {}).get("response")


def _status_pills(health) -> list[str]:
    """Only facts from /health and the last /predict response; nothing is guessed."""
    if health.kind != "ok":
        return [ui.pill("bad", "x", "API offline")]
    pills = [ui.pill("ok", "dot", "API online")]
    if health.data.get("model_loaded"):
        pills.append(ui.pill("ok", "dot", "Model loaded"))
    else:
        pills.append(ui.pill("warn", "alert", "Model not loaded"))
    last = _last_response()
    if last:
        pills.append(ui.pill("info", "shield", f"Model <b>{escape(str(last['model']))}</b>"))
        pills.append(ui.pill("info", "percent", f"Threshold <b>{float(last['threshold']):g}</b>"))
    return pills


def _sidebar(health) -> str:
    online = health.kind == "ok"
    loaded = online and bool(health.data.get("model_loaded"))
    last = _last_response()
    threshold = ui.state("muted", "after a scan") if not last else f"<b>{float(last['threshold']):g}</b>"
    status = ui.side_block("System status", [
        ("API", ui.state("ok", "Online") if online else ui.state("bad", "Offline")),
        ("Model", ui.state("ok", "Loaded") if loaded else ui.state("warn" if online else "muted", "Not loaded" if online else "Unknown")),
        ("Threshold", threshold),
    ])

    metrics = data.metrics() if online else None
    if metrics is not None and metrics.kind == "ok":
        m = metrics.data
        sha = utils.short_sha(m.get("pipeline_sha256"))
        thr = m.get("threshold")
        rows = [
            ("Model", f"<b>{escape(utils.model_display_name(m.get('selected_model', '?')))}</b>"),
            ("Threshold", f"<b>{thr:g}</b>" if utils.is_number(thr) else ui.state("muted", utils.NOT_COMPUTED)),
            ("SHA-256", f'<b title="{escape(str(m.get("pipeline_sha256")))}">{escape(sha)}</b>' if sha
             else ui.state("muted", "not recorded")),
        ]
        if m.get("evaluated_at"):
            rows.append(("Evaluated", f"<b>{escape(str(m['evaluated_at'])[:10])}</b>"))
        card = ui.side_block("Model card", rows, "The evaluated pipeline, from metrics.json (GET /metrics).")
    else:
        card = ui.side_block("Model card", [("Metrics", ui.state("muted", "not available"))])

    return status + card


# Header and sidebar are filled after the page ran, so a scan made in this run shows up at once.
header_slot = st.empty()
sidebar_slot = st.sidebar.empty()

page = st.navigation([
    st.Page(scan.render, title="Scan", icon=":material/radar:", url_path="scan", default=True),
    st.Page(performance.render, title="AI Performance", icon=":material/monitoring:", url_path="performance"),
    st.Page(about.render, title="About", icon=":material/info:", url_path="about"),
])
page.run()

health = data.health()
with sidebar_slot.container():
    ui.html(_sidebar(health))
with header_slot.container():
    ui.html(ui.header(_status_pills(health)))
