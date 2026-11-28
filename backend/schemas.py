"""Pydantic request/response schemas.

Must stay in sync with docs/integration-contract.md.
Used: HealthResponse, PredictResponse. The others are the agreed contract.
"""

from typing import Literal, Optional, Union

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    version: str
    model_loaded: bool
    # Optional additions (contract section 4): how the model is running and, if degraded, why.
    model_mode: Optional[Literal["hybrid", "v1_only", "v1_fallback"]] = None
    model_error: Optional[str] = None


class FeatureContribution(BaseModel):
    feature: str
    value: float  # SHAP contribution (log-odds)
    # Optional additions from the hybrid detector:
    direction: Optional[Literal["towards_attack", "towards_normal"]] = None
    feature_value: Optional[Union[int, float, str]] = None  # the row's raw value (number or category)
    reason: Optional[str] = None  # plain-language explanation


class PredictionItem(BaseModel):
    row: int
    label: Literal["Normal", "Attack"]
    attack_probability: float = Field(ge=0, le=1)  # raw model score, not calibrated
    risk_score: int = Field(ge=0, le=100)
    attack_category: Optional[str] = None  # family, only for detected attacks (hybrid detector)
    top_features: Optional[list[FeatureContribution]] = None  # SHAP top 5 (hybrid detector)
    # Optional additions from the hybrid detector (contract section 3). "label" stays the v1 decision.
    status: Optional[Literal["normal_activity", "detected_attack", "suspicious_unknown"]] = None
    status_label: Optional[str] = None
    anomaly_score: Optional[float] = None  # Isolation Forest novelty score, higher = more unusual
    anomaly_threshold: Optional[float] = None
    detection_source: Optional[Literal["xgboost", "isolation_forest", "both"]] = None
    recommended_action: Optional[str] = None
    novelty_enabled: Optional[bool] = None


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
