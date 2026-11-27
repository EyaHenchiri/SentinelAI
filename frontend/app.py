"""Streamlit dashboard - landing page.

Owner: Person 2 (Full Stack).
Run: streamlit run frontend/app.py
"""

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"

st.set_page_config(page_title="SentinelAI", page_icon="🛡️", layout="wide")

st.title("🛡️ SentinelAI")
st.subheader("AI-powered Intrusion Detection System (NSL-KDD)")

st.markdown(
    "Upload network connection records and SentinelAI classifies each one as "
    "**Normal** or **Attack**."
)

st.markdown("### Backend status")
try:
    resp = requests.get(f"{API_URL}/health", timeout=3)
    resp.raise_for_status()
    data = resp.json()
    st.success(f"API online - version {data['version']}")
    if not data.get("model_loaded"):
        st.info("No trained model loaded yet.")
except requests.RequestException:
    st.error(f"API not reachable at {API_URL}. Start it with: uvicorn backend.main:app --reload")

# TODO(Person 2): CSV upload + validation page
# TODO(Person 2): predictions table, Normal/Attack totals, Plotly charts
# TODO(Person 2): risk scores and visual alerts
# TODO(Person 2): history page, CSV/PDF export, dataset replay
