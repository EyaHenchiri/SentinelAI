"""Tests for backend/csv_validation.py.

Fixtures in tests/fixtures/ are copies of Person 1's models/schema.json and data/sample.csv
(from origin/feature/ai-ml, commit 6c00ff4). They are test inputs only.
"""

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient

from backend.csv_validation import (
    CSVValidationError,
    FileTooLargeError,
    UploadError,
    validate_csv,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SCHEMA = json.loads((FIXTURES / "schema.json").read_text(encoding="utf-8"))
SAMPLE_BYTES = (FIXTURES / "sample.csv").read_bytes()
FEATURES = [f["name"] for f in SCHEMA["features"]]


def sample_df() -> pd.DataFrame:
    """The sample as text cells, easy to modify in tests."""
    return pd.read_csv(FIXTURES / "sample.csv", dtype=str, keep_default_na=False)


def to_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def errors_of(raw: bytes) -> list[str]:
    with pytest.raises(CSVValidationError) as exc_info:
        validate_csv(raw, SCHEMA)
    return exc_info.value.errors


# --- valid inputs ---------------------------------------------------------


def test_valid_sample():
    df = validate_csv(SAMPLE_BYTES, SCHEMA)
    assert list(df.columns) == FEATURES
    assert len(df) == 20
    for f in SCHEMA["features"]:
        kind = df[f["name"]].dtype.kind
        assert kind == {"int": "i", "float": "f", "category": "O"}[f["dtype"]], f["name"]


def test_reordered_columns_are_put_back_in_schema_order():
    df = sample_df()
    shuffled = df[list(reversed(df.columns))]
    out = validate_csv(to_bytes(shuffled), SCHEMA)
    assert list(out.columns) == FEATURES
    pd.testing.assert_frame_equal(out, validate_csv(SAMPLE_BYTES, SCHEMA))


def test_label_and_difficulty_are_accepted_then_dropped():
    df = sample_df()
    df["label"] = "normal"
    df["difficulty"] = "21"
    out = validate_csv(to_bytes(df), SCHEMA)
    assert list(out.columns) == FEATURES


def test_unknown_category_is_accepted():
    df = sample_df()
    df.loc[0, "service"] = "brand_new_service"
    out = validate_csv(to_bytes(df), SCHEMA)
    assert out.loc[0, "service"] == "brand_new_service"


def test_utf8_bom_is_accepted():
    out = validate_csv(b"\xef\xbb\xbf" + SAMPLE_BYTES, SCHEMA)
    assert list(out.columns) == FEATURES


def test_integer_written_with_dot_zero_is_accepted():
    df = sample_df()
    df.loc[0, "duration"] = "3.0"
    assert validate_csv(to_bytes(df), SCHEMA).loc[0, "duration"] == 3


# --- structure errors -----------------------------------------------------


def test_missing_column():
    errors = errors_of(to_bytes(sample_df().drop(columns=["src_bytes"])))
    assert any("Missing columns" in e and "'src_bytes'" in e for e in errors)


def test_duplicate_column_is_detected_from_raw_header():
    lines = SAMPLE_BYTES.decode("utf-8").splitlines()
    lines = [line + "," + line.split(",")[0] for line in lines]  # repeat 'duration'
    errors = errors_of("\n".join(lines).encode("utf-8"))
    assert any("Duplicate columns" in e and "'duration'" in e for e in errors)


def test_unknown_column():
    df = sample_df()
    df["source_ip"] = "10.0.0.1"
    errors = errors_of(to_bytes(df))
    assert any("Unexpected columns" in e and "'source_ip'" in e for e in errors)


def test_empty_file():
    assert errors_of(b"") == ["File is empty."]
    assert errors_of(b"  \n\n") == ["File is empty."]


def test_header_only():
    header = SAMPLE_BYTES.decode("utf-8").splitlines()[0]
    assert errors_of((header + "\n").encode("utf-8")) == ["File has a header but no data rows."]


def test_not_utf8():
    errors = errors_of(SAMPLE_BYTES.decode("utf-8").encode("utf-16"))
    assert "not valid UTF-8" in errors[0]


def test_row_with_too_many_fields_is_unreadable():
    raw = SAMPLE_BYTES.decode("utf-8").rstrip("\n").splitlines()
    raw[2] += ",extra"
    errors = errors_of("\n".join(raw).encode("utf-8"))
    assert "CSV is unreadable" in errors[0]


# --- value errors ---------------------------------------------------------


@pytest.mark.parametrize("token", ["", "NaN", "nan", "null"])
def test_null_and_nan_values(token):
    df = sample_df()
    df.loc[3, "src_bytes"] = token
    errors = errors_of(to_bytes(df))
    assert errors == ["Column 'src_bytes': empty or null value (NaN/null not allowed) at rows 3."]


def test_nan_in_category():
    df = sample_df()
    df.loc[0, "protocol_type"] = "NaN"
    assert any("'protocol_type'" in e and "null" in e for e in errors_of(to_bytes(df)))


@pytest.mark.parametrize("token", ["inf", "-inf", "Infinity"])
def test_infinite_values(token):
    df = sample_df()
    df.loc[1, "dst_bytes"] = token
    assert errors_of(to_bytes(df)) == ["Column 'dst_bytes': infinite value not allowed at rows 1."]


def test_not_a_number():
    df = sample_df()
    df.loc[0, "count"] = "abc"
    assert errors_of(to_bytes(df)) == ["Column 'count': not a number at rows 0."]


def test_negative_integer():
    df = sample_df()
    df.loc[2, "duration"] = "-5"
    assert errors_of(to_bytes(df)) == ["Column 'duration': must be >= 0 at rows 2."]


def test_integer_with_decimals():
    df = sample_df()
    df.loc[4, "duration"] = "1.5"
    assert errors_of(to_bytes(df)) == [
        "Column 'duration': must be a whole number (no decimals) at rows 4."
    ]


def test_rate_above_one():
    df = sample_df()
    df.loc[0, "serror_rate"] = "1.2"
    assert errors_of(to_bytes(df)) == ["Column 'serror_rate': must be between 0 and 1 at rows 0."]


def test_only_first_five_rows_are_listed():
    df = sample_df()
    df.loc[:7, "duration"] = "-1"  # rows 0..7 = 8 bad rows
    assert errors_of(to_bytes(df)) == ["Column 'duration': must be >= 0 at rows 0, 1, 2, 3, 4 (+3 more)."]


def test_several_problems_are_all_reported():
    df = sample_df()
    df.loc[0, "duration"] = "-1"
    df.loc[1, "serror_rate"] = "2"
    assert len(errors_of(to_bytes(df))) == 2


# --- limits -------------------------------------------------------------


def test_too_many_rows(monkeypatch):
    monkeypatch.setenv("MAX_ROWS", "10")
    assert errors_of(SAMPLE_BYTES) == ["Too many rows: 20 (max 10, MAX_ROWS)."]


def test_file_too_large(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")  # about 1 KB, the sample is bigger
    with pytest.raises(FileTooLargeError):
        validate_csv(SAMPLE_BYTES, SCHEMA)


# --- HTTP error format (FastAPI default {"detail": ...}) ------------------


def make_client() -> TestClient:
    """Tiny app that uses validate_csv the way /predict will."""
    app = FastAPI()

    @app.post("/check")
    async def check(request: Request):
        try:
            df = validate_csv(await request.body(), SCHEMA)
        except UploadError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail)
        return {"rows": len(df)}

    return TestClient(app)


def test_http_422_detail_is_a_list_of_problems():
    resp = make_client().post("/check", content=b"")
    assert resp.status_code == 422
    assert resp.json() == {"detail": ["File is empty."]}


def test_http_413_when_file_too_large(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "0.001")
    resp = make_client().post("/check", content=SAMPLE_BYTES)
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"]


def test_http_200_on_valid_sample():
    resp = make_client().post("/check", content=SAMPLE_BYTES)
    assert resp.status_code == 200
    assert resp.json() == {"rows": 20}
