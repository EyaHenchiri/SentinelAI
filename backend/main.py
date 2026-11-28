"""FastAPI application.

Owner: Person 2 (Full Stack).
Run: uvicorn backend.main:app --reload
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

from backend import database, prediction
from backend.csv_validation import FileTooLargeError, UploadError, max_upload_bytes, validate_csv
from backend.schemas import HealthResponse, PredictResponse

APP_VERSION = "0.1.0"
MODEL_NOT_LOADED = (
    "Model not loaded: place pipeline.joblib, config.json and schema.json in models/ and restart the API."
)

logger = logging.getLogger("uvicorn.error")  # shows in the uvicorn console


@asynccontextmanager
async def lifespan(app: FastAPI):
    message = prediction.init_model()
    (logger.info if prediction.model_loaded() else logger.warning)(message)
    database.init_db()
    yield


app = FastAPI(title="SentinelAI API", version=APP_VERSION, lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=APP_VERSION, model_loaded=prediction.model_loaded())


@app.post("/predict", response_model=PredictResponse)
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
    analysis_id = database.save_analysis(filename, model.name, model.threshold, total, normal, attack)
    return PredictResponse(
        analysis_id=analysis_id,
        model=model.name,
        threshold=model.threshold,
        summary={"total": total, "normal": normal, "attack": attack},
        predictions=results,
    )


# TODO(Person 2): GET  /metrics
# TODO(Person 2): GET  /models
# TODO(Person 2): GET  /history
# TODO(Person 2): GET  /export/{id}
