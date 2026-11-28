"""Cached API reads shared by the sidebar and the pages.

Owner: Person 2 (Full Stack). Short TTLs: status changes show up within seconds.
"""

import streamlit as st

import api


@st.cache_data(ttl=5, show_spinner=False)
def health() -> api.ApiResult:
    return api.get_health()


@st.cache_data(ttl=30, show_spinner=False)
def metrics() -> api.ApiResult:
    return api.get_metrics()


@st.cache_data(ttl=5, show_spinner=False)
def history() -> api.ApiResult:
    return api.get_history()


@st.cache_data(ttl=600, show_spinner=False, max_entries=40)
def export(analysis_id: int, fmt: str, lang: str = "en") -> api.ApiResult:
    """A stored analysis never changes, so its files can be cached by id, format and language."""
    return api.get_export(analysis_id, fmt, lang)
