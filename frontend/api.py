"""HTTP client for the SentinelAI API. The dashboard talks to the backend only through here.

Owner: Person 2 (Full Stack). No Streamlit import, so it can be tested on its own.
API URL: env var API_URL (default http://127.0.0.1:8000).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import requests

DEFAULT_API_URL = "http://127.0.0.1:8000"
HEALTH_TIMEOUT = 3  # seconds
PREDICT_TIMEOUT = (5, 180)  # (connect, read) seconds: a 50,000-row scan can take a while
EXPORT_TIMEOUT = (3, 60)  # a PDF of a large scan takes a few seconds


def api_url() -> str:
    return os.getenv("API_URL", DEFAULT_API_URL).rstrip("/")


@dataclass
class ApiResult:
    """kind: ok | invalid (422) | too_large (413) | no_model (503) | not_found (404) | offline | timeout | error"""

    kind: str
    data: dict | list = field(default_factory=dict)
    detail: object = None
    status: int | None = None
    content: bytes = b""  # raw body of a file download (GET /export)


def _get(path: str) -> ApiResult:
    try:
        resp = requests.get(f"{api_url()}{path}", timeout=HEALTH_TIMEOUT)
    except requests.Timeout:
        return ApiResult("timeout")
    except requests.RequestException:
        return ApiResult("offline")
    return classify_response(resp.status_code, resp)


def get_health() -> ApiResult:
    return _get("/health")


def get_metrics() -> ApiResult:
    """GET /metrics. kind "no_model" here means 503: metrics.json missing or unreadable."""
    return _get("/metrics")


def get_history() -> ApiResult:
    """GET /history: list of {id, created_at, filename, total, attack}, newest first."""
    return _get("/history")


def get_export(analysis_id: int, fmt: str, lang: str = "en") -> ApiResult:
    """GET /export/{id}?format=csv|pdf&lang=en|fr. On success the file bytes are in .content."""
    try:
        resp = requests.get(f"{api_url()}/export/{int(analysis_id)}", params={"format": fmt, "lang": lang},
                            timeout=EXPORT_TIMEOUT)
    except requests.Timeout:
        return ApiResult("timeout")
    except requests.RequestException:
        return ApiResult("offline")
    if resp.status_code == 200:
        return ApiResult("ok", status=200, content=resp.content)
    return classify_response(resp.status_code, resp)


def post_predict(filename: str, raw_bytes: bytes) -> ApiResult:
    try:
        resp = requests.post(
            f"{api_url()}/predict",
            files={"file": (filename, raw_bytes, "text/csv")},
            timeout=PREDICT_TIMEOUT,
        )
    except requests.Timeout:
        return ApiResult("timeout")
    except requests.RequestException:
        return ApiResult("offline")
    return classify_response(resp.status_code, resp)


def classify_response(status: int, resp: requests.Response) -> ApiResult:
    if status == 200:
        return ApiResult("ok", data=resp.json(), status=status)
    kind = {422: "invalid", 413: "too_large", 503: "no_model", 404: "not_found"}.get(status, "error")
    return ApiResult(kind, status=status, detail=_detail(resp))


def _detail(resp: requests.Response) -> object:
    try:
        return resp.json().get("detail")
    except ValueError:
        return resp.text[:500] or None
