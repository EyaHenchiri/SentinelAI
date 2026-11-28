"""Cached API reads shared by the header, the sidebar and the pages.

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
