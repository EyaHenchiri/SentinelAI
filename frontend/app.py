"""SentinelAI dashboard: entry point, navigation and status header.

Owner: Person 2 (Full Stack).
Run from the project root: streamlit run frontend/app.py
API address: env var API_URL (default http://127.0.0.1:8000). The dashboard only talks to the API.
"""

from html import escape

import streamlit as st

import api
import styles as ui
from views import about, performance, scan

st.set_page_config(page_title="SentinelAI", page_icon=":material/shield:", layout="wide")
ui.inject_css()


@st.cache_data(ttl=5, show_spinner=False)
def _health() -> api.ApiResult:
    return api.get_health()


def _status_pills() -> list[str]:
    """Only facts from /health and the last /predict response; nothing is guessed."""
    health = _health()
    if health.kind != "ok":
        return [ui.pill("bad", "x", "API offline")]
    pills = [ui.pill("ok", "dot", "API online")]
    if health.data.get("model_loaded"):
        pills.append(ui.pill("ok", "dot", "Model loaded"))
    else:
        pills.append(ui.pill("warn", "alert", "Model not loaded"))
    last = (st.session_state.get("scan") or {}).get("response")
    if last:
        pills.append(ui.pill("info", "shield", f"Model <b>{escape(str(last['model']))}</b>"))
        pills.append(ui.pill("info", "percent", f"Threshold <b>{float(last['threshold']):g}</b>"))
    return pills


ui.html(ui.header(_status_pills()))

page = st.navigation([
    st.Page(scan.render, title="Scan", icon=":material/radar:", url_path="scan", default=True),
    st.Page(performance.render, title="AI Performance", icon=":material/monitoring:", url_path="performance"),
    st.Page(about.render, title="About", icon=":material/info:", url_path="about"),
])
page.run()
