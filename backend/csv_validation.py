"""CSV upload validation. See docs/integration-contract.md section 2.

Owner: Person 2 (Full Stack).

All column names and types come from `schema.json` (nothing hardcoded).
Row numbers in error messages are 0-based data rows, the same numbering as `row`
in the /predict response (the header is not counted).

Usage in an endpoint:
    try:
        df = validate_csv(raw_bytes, schema)
    except UploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
"""

from __future__ import annotations

import csv
import io
import os
from collections import Counter

import numpy as np
import pandas as pd

IGNORED_COLUMNS = ("label", "difficulty")  # allowed by the contract, dropped before prediction
NULL_TOKENS = {"", "nan", "null", "none", "na", "n/a"}  # compared lowercase, after strip
MAX_ROWS_SHOWN = 5  # row numbers listed per problem

DEFAULT_MAX_UPLOAD_MB = 10.0
DEFAULT_MAX_ROWS = 50_000


class UploadError(Exception):
    """Base class: carries the HTTP status code and the FastAPI `detail` payload."""

    status_code = 400

    @property
    def detail(self) -> object:
        return str(self)


class FileTooLargeError(UploadError):
    """Upload bigger than MAX_UPLOAD_MB. Maps to HTTP 413."""

    status_code = 413


class CSVValidationError(UploadError):
    """One or more problems with the CSV content. Maps to HTTP 422, detail = list of problems."""

    status_code = 422

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors

    @property
    def detail(self) -> list[str]:
        return self.errors


def max_upload_bytes() -> int:
    """Upload size limit in bytes, from env var MAX_UPLOAD_MB (default 10)."""
    return int(float(os.getenv("MAX_UPLOAD_MB", DEFAULT_MAX_UPLOAD_MB)) * 1024 * 1024)


def max_rows() -> int:
    """Data row limit, from env var MAX_ROWS (default 50000)."""
    return int(os.getenv("MAX_ROWS", DEFAULT_MAX_ROWS))


def validate_csv(raw_bytes: bytes, schema: dict) -> pd.DataFrame:
    """Validate an uploaded CSV against `schema` and return a clean DataFrame.

    The result has exactly the schema columns, in schema order, with int / float / str values.
    Raises FileTooLargeError (413) or CSVValidationError (422).
    """
    limit = max_upload_bytes()
    if len(raw_bytes) > limit:
        raise FileTooLargeError(
            f"File is too large: {len(raw_bytes)} bytes (max {limit} bytes, MAX_UPLOAD_MB)."
        )

    text = _decode(raw_bytes)
    header = _read_header(text)
    _check_columns(header, schema)

    df = _read_rows(text)
    if len(df) > max_rows():
        raise CSVValidationError([f"Too many rows: {len(df)} (max {max_rows()}, MAX_ROWS)."])

    names = [f["name"] for f in schema["features"]]
    df = df[names]  # drops label/difficulty and reorders to the schema order

    errors: list[str] = []
    clean: dict[str, pd.Series] = {}
    for feature in schema["features"]:
        clean[feature["name"]] = _check_column(df[feature["name"]], feature, errors)
    if errors:
        raise CSVValidationError(errors)
    return pd.DataFrame(clean, columns=names)


# --- structure ---------------------------------------------------------------


def _decode(raw_bytes: bytes) -> str:
    if not raw_bytes.strip():
        raise CSVValidationError(["File is empty."])
    try:
        text = raw_bytes.decode("utf-8-sig")  # also removes a UTF-8 BOM
    except UnicodeDecodeError as exc:
        raise CSVValidationError(
            [f"File is not valid UTF-8 (invalid byte at position {exc.start}). Save it as UTF-8 CSV."]
        ) from None
    if "\x00" in text:
        raise CSVValidationError(["File is not a text CSV (contains NUL bytes)."])
    return text


def _read_header(text: str) -> list[str]:
    """Read the raw header with the csv module, before pandas renames duplicates."""
    try:
        header = next(csv.reader(io.StringIO(text)), [])
    except csv.Error as exc:
        raise CSVValidationError([f"CSV is unreadable: {exc}."]) from None
    if not header:
        raise CSVValidationError(["File is empty."])
    return header


def _check_columns(header: list[str], schema: dict) -> None:
    errors: list[str] = []
    duplicates = [name for name, n in Counter(header).items() if n > 1]
    if duplicates:
        errors.append(f"Duplicate columns: {_join(duplicates)}.")

    expected = [f["name"] for f in schema["features"]]
    present = set(header)
    missing = [name for name in expected if name not in present]
    if missing:
        errors.append(f"Missing columns ({len(missing)}): {_join(missing)}.")

    allowed = set(expected) | set(IGNORED_COLUMNS)
    unexpected = [name for name in dict.fromkeys(header) if name not in allowed]
    if unexpected:
        errors.append(
            f"Unexpected columns ({len(unexpected)}): {_join(unexpected)}. "
            f"Only {_join(IGNORED_COLUMNS)} are allowed besides the {len(expected)} features."
        )
    if errors:
        raise CSVValidationError(errors)


def _read_rows(text: str) -> pd.DataFrame:
    """Read every cell as text; type checks are done column by column afterwards."""
    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, na_filter=False)
    except (pd.errors.ParserError, csv.Error) as exc:
        raise CSVValidationError([f"CSV is unreadable: {exc}".strip()]) from None
    if df.empty:
        raise CSVValidationError(["File has a header but no data rows."])
    return df


# --- values ------------------------------------------------------------------


def _check_column(values: pd.Series, feature: dict, errors: list[str]) -> pd.Series:
    """Append problems for one column to `errors`; return the typed column."""
    name, dtype = feature["name"], feature["dtype"]
    text = values.fillna("").astype(str).str.strip()  # short rows give NaN cells
    is_null = text.str.lower().isin(NULL_TOKENS)
    _report(errors, name, "empty or null value (NaN/null not allowed)", is_null)

    if dtype == "category":
        return text  # unknown categories are accepted: the pipeline ignores them

    if dtype not in ("int", "float"):
        raise ValueError(f"schema.json: unknown dtype {dtype!r} for column {name!r}")

    numbers = pd.to_numeric(text.where(~is_null), errors="coerce")
    not_number = numbers.isna() & ~is_null
    _report(errors, name, "not a number", not_number)
    infinite = np.isinf(numbers)
    _report(errors, name, "infinite value not allowed", infinite)

    ok = ~(is_null | not_number | infinite)
    if dtype == "int":
        _report(errors, name, "must be a whole number (no decimals)", ok & (numbers % 1 != 0))
        _report(errors, name, "must be >= 0", ok & (numbers < 0))
    if name.endswith("_rate"):
        _report(errors, name, "must be between 0 and 1", ok & ((numbers < 0) | (numbers > 1)))

    # Bad cells are already reported (so validate_csv will raise); replace them only so the cast works.
    if dtype == "int":
        return numbers.where(ok, 0).astype("int64")
    return numbers.astype("float64")


def _report(errors: list[str], column: str, problem: str, mask: pd.Series) -> None:
    rows = np.flatnonzero(mask.to_numpy())
    if len(rows) == 0:
        return
    shown = ", ".join(str(r) for r in rows[:MAX_ROWS_SHOWN])
    more = f" (+{len(rows) - MAX_ROWS_SHOWN} more)" if len(rows) > MAX_ROWS_SHOWN else ""
    errors.append(f"Column '{column}': {problem} at rows {shown}{more}.")


def _join(names) -> str:
    return ", ".join(f"'{n}'" for n in names)
