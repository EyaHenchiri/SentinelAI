"""FastAPI application.

Owner: Person 2 (Full Stack).
Run: uvicorn backend.main:app --reload
"""

from fastapi import FastAPI

from backend.schemas import HealthResponse

APP_VERSION = "0.1.0"

app = FastAPI(title="SentinelAI API", version=APP_VERSION)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    # TODO(Person 2): set model_loaded=True once models/pipeline.joblib is loaded.
    return HealthResponse(status="ok", version=APP_VERSION, model_loaded=False)


# TODO(Person 2): POST /predict      (see docs/integration-contract.md)
# TODO(Person 2): GET  /metrics
# TODO(Person 2): GET  /models
# TODO(Person 2): GET  /history
# TODO(Person 2): GET  /export/{id}
