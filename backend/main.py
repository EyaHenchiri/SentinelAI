"""FastAPI application.

Owner: Person 2 (Full Stack).
Run: uvicorn backend.main:app --reload
"""

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from typing import Literal

from fastapi import FastAPI, File, HTTPException, Query, Response, UploadFile

from backend import database, export, prediction
from backend.csv_validation import FileTooLargeError, UploadError, max_upload_bytes, validate_csv
from backend.schemas import HealthResponse, HistoryItem, PredictResponse

APP_VERSION = "0.1.0"
MODEL_NOT_LOADED = (
    "Model not loaded: place pipeline.joblib, config.json and schema.json in models/ and restart the API."
)
METRICS_MISSING = "Metrics not available: metrics.json is missing from the models folder (run python -m ml.evaluate)."
METRICS_UNREADABLE = "Metrics not available: metrics.json could not be read as a JSON object."

logger = logging.getLogger("uvicorn.error")  # shows in the uvicorn console


@asynccontextmanager
async def lifespan(app: FastAPI):
    message = prediction.init_model()
    degraded = not prediction.model_loaded() or prediction.model_error()
    (logger.warning if degraded else logger.info)(message)
    database.init_db()
    yield


app = FastAPI(title="SentinelAI API", version=APP_VERSION, lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok", version=APP_VERSION, model_loaded=prediction.model_loaded(),
        model_mode=prediction.model_mode(), model_error=prediction.model_error(),
    )


# exclude_unset: the optional detector fields appear only when the detector filled them,
# so a v1-only answer keeps exactly the contract keys.
@app.post("/predict", response_model=PredictResponse, response_model_exclude_unset=True)
def predict(file: UploadFile = File(...)) -> PredictResponse:
    """Classify every row of an uploaded CSV (contract section 2) as Normal or Attack.

    Order of checks: 503 no model -> 413 too large -> 422 invalid CSV -> 200.
    Sync endpoint on purpose: FastAPI runs it in a thread, so the CPU-bound
    prediction does not block the event loop.
    """
    model = prediction.get_model()
    if model is None:
        raise HTTPException(status_code=503, detail=MODEL_NOT_LOADED)

    limit = max_upload_bytes()
    raw = file.file.read(limit + 1)  # bounded read: never load more than limit + 1 bytes
    try:
        if len(raw) > limit:
            raise FileTooLargeError(f"File is too large: more than {limit} bytes (max MAX_UPLOAD_MB).")
        df = validate_csv(raw, model.schema)
    except UploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None

    results = prediction.predict(df)
    total = len(results)
    attack = sum(r["label"] == "Attack" for r in results)
    normal = total - attack
    if total != len(df) or normal + attack != total:
        raise RuntimeError("prediction count does not match the uploaded rows")

    filename = Path(file.filename or "upload.csv").name[:255]
    analysis_id = database.save_analysis(
        filename, model.name, model.threshold, total, normal, attack, results, model.sha256,
        prediction.model_mode(),
    )
    return PredictResponse(
        analysis_id=analysis_id,
        model=model.name,
        threshold=model.threshold,
        summary={"total": total, "normal": normal, "attack": attack},
        predictions=results,
    )


def _reject_constant(name: str) -> None:
    raise ValueError(f"non-standard JSON value {name}")


@app.get("/metrics")
def metrics() -> dict:
    """Contents of MODELS_DIR/metrics.json, as written by ml/evaluate.py (read on every call).

    503 if the file is missing, unreadable, not valid JSON (NaN/Infinity included) or not an object.
    """
    path = prediction.models_dir() / "metrics.json"
    if not path.is_file():
        raise HTTPException(status_code=503, detail=METRICS_MISSING)
    try:
        data = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        logger.warning("Could not read %s: %s", path, exc)
        raise HTTPException(status_code=503, detail=METRICS_UNREADABLE) from None
    if not isinstance(data, dict):
        raise HTTPException(status_code=503, detail=METRICS_UNREADABLE)
    return data


@app.get("/history", response_model=list[HistoryItem])
def history() -> list[HistoryItem]:
    """Every stored analysis, newest first (contract section 4)."""
    return [HistoryItem(**row) for row in database.list_analyses()]


@app.get("/export/{analysis_id}")
def export_analysis(
    analysis_id: int,
    format: Literal["csv", "pdf"] = Query("csv"),
    lang: Literal["en", "fr"] = Query("en"),
) -> Response:
    """One analysis as CSV (every row) or as a 1-2 page PDF report, in English (default) or French.

    404 if the id does not exist. lang only changes the file's headings and labels, never the data.
    """
    analysis = database.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail=f"Analysis {analysis_id} not found.")
    rows = database.get_predictions(analysis_id)
    name = f"sentinelai_analysis_{analysis_id}.{format}"
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    if format == "csv":
        return Response(export.analysis_csv(rows, lang), media_type="text/csv; charset=utf-8", headers=headers)
    return Response(export.analysis_pdf(analysis, rows, lang), media_type="application/pdf", headers=headers)


# TODO(Person 2): GET  /models
