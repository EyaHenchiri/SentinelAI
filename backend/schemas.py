"""Pydantic request/response schemas.

Must stay in sync with docs/integration-contract.md.
Used: HealthResponse, PredictResponse. The others are the agreed contract.
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    version: str
    model_loaded: bool


class FeatureContribution(BaseModel):
    feature: str
    value: float  # SHAP contribution


class PredictionItem(BaseModel):
    row: int
    label: Literal["Normal", "Attack"]
    attack_probability: float = Field(ge=0, le=1)  # raw model score, not calibrated
    risk_score: int = Field(ge=0, le=100)
    attack_category: Optional[str] = None  # bonus multiclass
    top_features: Optional[list[FeatureContribution]] = None  # SHAP, optional


class PredictionSummary(BaseModel):
    total: int
    normal: int
    attack: int


class PredictResponse(BaseModel):
    analysis_id: int
    model: str
    threshold: float
    summary: PredictionSummary
    predictions: list[PredictionItem]


class ModelInfo(BaseModel):
    name: str
    task: Literal["binary", "multiclass"]
    available: bool
    selected: bool


class HistoryItem(BaseModel):
    id: int
    created_at: str  # ISO 8601
    filename: str
    total: int
    attack: int
