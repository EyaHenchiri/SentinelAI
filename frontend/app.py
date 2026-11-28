"""SentinelAI console: entry point, theme, navigation and sidebar.

Owner: Person 2 (Full Stack).
Run from the project root: streamlit run frontend/app.py
API address: env var API_URL (default http://127.0.0.1:8000). The console only talks to the API.

Theme: Dark / Light in the sidebar, remembered in st.session_state["theme_mode"]. Our own CSS follows
the mode on every run. Streamlit's own widgets (table, select, uploader) take their colours from the
config, which Streamlit sends at the start of a run: when the mode changes we update the config and
rerun once. Limit: that config is shared by the whole server, so two people using different modes at
the same time would swap each other's widget colours (fine for a one-person demo).
"""

from html import escape

import streamlit as st
from streamlit import config as st_config

import data
import styles as ui
import theme as t
import utils
from i18n import DEFAULT_LANG, LANGS, current_lang
from i18n import t as tr
from views import about, history, performance, scan

st.set_page_config(page_title="SentinelAI", page_icon=":material/shield:", layout="wide")

THEME_LABELS = {"Dark": "dark", "Light": "light"}


def _apply_theme() -> str:
    """Mode from the sidebar control; push it to Streamlit's config and rerun once when it changed."""
    choice = st.session_state.get(ui.lang_key("theme_choice"))  # None when clicked again or not drawn yet
    mode = THEME_LABELS.get(choice) or st.session_state.get("theme_mode") or t.DEFAULT_MODE
    st.session_state["theme_mode"] = mode
    wanted = t.streamlit_theme(mode)
    if any(st_config.get_option(k) != v for k, v in wanted.items()):
        for key, value in wanted.items():
            st_config.set_option(key, value)
        st.rerun()  # the next run starts with the new theme sent to the browser
    return mode


def _apply_lang() -> str:
    """Language from the sidebar EN / FR control, kept in st.session_state["lang"] (English by default)."""
    choice = st.session_state.get("lang_choice")  # None when the selected option is clicked again
    lang = choice.lower() if choice and choice.lower() in LANGS else st.session_state.get("lang", DEFAULT_LANG)
    st.session_state["lang"] = lang
    return lang


_apply_lang()  # first: the theme control's key depends on the language
mode = _apply_theme()
ui.inject_css(mode)
st.logo(ui.logo_svg(mode), size="large")


def _last_response() -> dict | None:
    return (st.session_state.get("scan") or {}).get("response")


def _sidebar(health) -> str:
    """System status (from /health and the last scan) and the model card (from /metrics). Nothing guessed."""
    online = health.kind == "ok"
    loaded = online and bool(health.data.get("model_loaded"))
    last = _last_response()
    mode_text, mode_kind, mode_reason = utils.mode_info(health.data if online else None, current_lang())
    status = ui.side_block(tr("side.status"), [
        (tr("side.api"), ui.state("ok", tr("side.online")) if online else ui.state("bad", tr("side.offline"))),
        (tr("side.model"), ui.state("ok", tr("side.loaded")) if loaded else
         (ui.state("warn", tr("side.not_loaded")) if online else ui.state("muted", tr("side.unknown")))),
        (tr("side.mode"), ui.state({"ok": "ok", "warn": "warn", "bad": "bad"}.get(mode_kind, "muted"), mode_text)),
        (tr("side.threshold"), f"{float(last['threshold']):g}" if last else ui.state("muted", tr("side.after_scan"))),
    ], mode_reason or "")
    metrics = data.metrics() if online else None
    if metrics is not None and metrics.kind == "ok":
        m = metrics.data
        sha = utils.short_sha(m.get("pipeline_sha256"))
        thr = m.get("threshold")
        rows = [
            (tr("side.model"), escape(utils.model_display_name(m.get("selected_model", "?")))),
            (tr("side.threshold"), f"{thr:g}" if utils.is_number(thr) else ui.state("muted", tr("common.not_computed"))),
            (tr("side.sha"), f'<span title="{escape(str(m.get("pipeline_sha256")))}">{escape(sha)}</span>' if sha
             else ui.state("muted", tr("side.not_recorded"))),
        ]
        if m.get("evaluated_at"):
            rows.append((tr("side.evaluated"), escape(str(m["evaluated_at"])[:10])))
        card = ui.side_block(tr("side.model_card"), rows, tr("side.card_note"))
    else:
        card = ui.side_block(tr("side.model_card"), [(tr("side.metrics"), ui.state("muted", tr("side.not_available")))])
    return status + card


with st.sidebar:
    theme_col, lang_col = st.columns(2)
    with theme_col:  # fixed hidden labels: a translated label would reset the widget (see ui.widget_label)
        ui.widget_label(tr("side.theme"))
        current = next(k for k, v in THEME_LABELS.items() if v == mode)
        st.segmented_control("Theme", list(THEME_LABELS), default=current, key=ui.lang_key("theme_choice"),
                             format_func=lambda o: tr(f"side.theme.{THEME_LABELS[o]}"), label_visibility="collapsed")
    with lang_col:
        ui.widget_label(tr("side.lang"))
        st.segmented_control("Language", ["EN", "FR"], default="EN", key="lang_choice", label_visibility="collapsed")
sidebar_slot = st.sidebar.empty()

page = st.navigation([
    st.Page(scan.render, title=tr("nav.scan"), icon=":material/radar:", url_path="scan", default=True),
    st.Page(performance.render, title=tr("nav.performance"), icon=":material/monitoring:", url_path="performance"),
    st.Page(history.render, title=tr("nav.history"), icon=":material/history:", url_path="history"),
    st.Page(about.render, title=tr("nav.about"), icon=":material/info:", url_path="about"),
])
page.run()

# Filled after the page ran, so a scan made in this run shows up at once.
with sidebar_slot.container():
    ui.html(_sidebar(data.health()))
