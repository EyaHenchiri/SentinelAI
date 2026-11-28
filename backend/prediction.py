"""Shared prediction interface. See docs/integration-contract.md sections 1 and 3.

Owner: Person 2 (Full Stack) - implements loading and calling the artifacts.
Person 1 (AI/ML) guarantees the artifacts in models/ match the contract.

The model bundle (pipeline.joblib + config.json + schema.json) is loaded once at API
startup by `init_model()`. If anything is missing or inconsistent, no model is loaded
(the API answers 503) and the reason is logged. There is never a fake fallback.

Tests inject their own bundle with `set_model(build_model(fake_pipeline, config, schema))`.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODELS_DIR = PROJECT_ROOT / "models"
ATTACK_CLASS = 1  # binary target: 0 = Normal, 1 = Attack
VALID_DTYPES = {"int", "float", "category"}


class ModelLoadError(Exception):
    """The model bundle is missing or inconsistent. The message says why."""


class ModelNotLoadedError(Exception):
    """predict() was called while no model is loaded."""


@dataclass(frozen=True)
class LoadedModel:
    pipeline: Any
    config: dict
    schema: dict
    attack_index: int  # column of predict_proba that holds the Attack score
    sha256: str | None = None  # of pipeline.joblib, None for injected test models

    @property
    def name(self) -> str:
        return self.config["selected_model"]

    @property
    def threshold(self) -> float:
        return float(self.config["threshold"])

    @property
    def feature_names(self) -> list[str]:
        return [f["name"] for f in self.schema["features"]]


_model: LoadedModel | None = None


# --- paths --------------------------------------------------------------------


def models_dir() -> Path:
    """Artifact folder: env var MODELS_DIR (relative paths start at the project root)."""
    path = Path(os.getenv("MODELS_DIR", str(DEFAULT_MODELS_DIR)))
    return path if path.is_absolute() else PROJECT_ROOT / path


# --- loading ------------------------------------------------------------------


def build_model(pipeline: Any, config: dict, schema: dict, sha256: str | None = None) -> LoadedModel:
    """Check that pipeline, config and schema fit together. Raises ModelLoadError."""
    threshold = config.get("threshold")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise ModelLoadError(f"config.json: 'threshold' must be a number between 0 and 1, got {threshold!r}")
    if not isinstance(config.get("selected_model"), str) or not config["selected_model"]:
        raise ModelLoadError("config.json: 'selected_model' is missing")

    features = schema.get("features")
    if not isinstance(features, list) or not features:
        raise ModelLoadError("schema.json: 'features' must be a non-empty list")
    for f in features:
        if not isinstance(f, dict) or not f.get("name") or f.get("dtype") not in VALID_DTYPES:
            raise ModelLoadError(f"schema.json: invalid feature entry {f!r}")
    names = [f["name"] for f in features]
    if len(set(names)) != len(names):
        raise ModelLoadError("schema.json: duplicate feature names")

    if not callable(getattr(pipeline, "predict_proba", None)):
        raise ModelLoadError("pipeline has no predict_proba()")
    classes = getattr(pipeline, "classes_", None)
    if classes is None:
        raise ModelLoadError("pipeline has no classes_ (is it fitted?)")
    classes = list(classes)
    if len(classes) != 2 or ATTACK_CLASS not in classes:
        raise ModelLoadError(f"pipeline.classes_ must be binary and contain {ATTACK_CLASS} (Attack), got {classes}")

    fitted_names = getattr(pipeline, "feature_names_in_", None)
    if fitted_names is not None and list(fitted_names) != names:
        raise ModelLoadError("pipeline was fitted on different feature names/order than schema.json")

    return LoadedModel(pipeline, config, schema, classes.index(ATTACK_CLASS), sha256)


def load_model(directory: Path | None = None) -> LoadedModel:
    """Load pipeline.joblib, config.json and schema.json from `directory`. Raises ModelLoadError.

    Only load joblib files from a trusted source: unpickling can run code.
    """
    directory = directory or models_dir()
    paths = {name: directory / name for name in ("pipeline.joblib", "config.json", "schema.json")}
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise ModelLoadError(f"missing in {directory}: {', '.join(missing)}")

    try:
        config = json.loads(paths["config.json"].read_text(encoding="utf-8"))
        schema = json.loads(paths["schema.json"].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ModelLoadError(f"cannot read config.json / schema.json: {exc}") from None

    raw = paths["pipeline.joblib"].read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        pipeline = joblib.load(paths["pipeline.joblib"])
    except Exception as exc:  # any unpickling problem (version mismatch, corrupt file, ...)
        raise ModelLoadError(f"cannot load pipeline.joblib: {type(exc).__name__}: {exc}") from None
    return build_model(pipeline, config, schema, sha256)


def init_model() -> str:
    """Load the bundle at startup. Never raises; returns a message for the logs."""
    global _model
    try:
        _model = load_model()
    except ModelLoadError as exc:
        _model = None
        return f"Model NOT loaded ({exc}). /predict will answer 503."
    return (
        f"Model loaded: {_model.name}, threshold {_model.threshold}, "
        f"pipeline.joblib SHA-256 {_model.sha256}"
    )


def set_model(model: LoadedModel | None) -> None:
    """Replace the current model. For tests (inject a fake) and for unloading."""
    global _model
    _model = model


def get_model() -> LoadedModel | None:
    return _model


def model_loaded() -> bool:
    return _model is not None


# --- prediction ---------------------------------------------------------------


def predict(df: pd.DataFrame) -> list[dict]:
    """Predict on a DataFrame containing the 41 NSL-KDD feature columns.

    Returns one dict per row, in input order:
        {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}
    label = "Attack" if score >= threshold else "Normal" (score not rounded before comparing).
    """
    model = _model
    if model is None:
        raise ModelNotLoadedError("no model loaded")

    proba = np.asarray(model.pipeline.predict_proba(df[model.feature_names]))  # one call for the batch
    if proba.ndim != 2 or proba.shape[0] != len(df):
        raise RuntimeError(f"predict_proba returned shape {proba.shape} for {len(df)} rows")
    scores = proba[:, model.attack_index].astype(float)
    if not np.all(np.isfinite(scores)) or scores.min() < 0 or scores.max() > 1:
        raise RuntimeError("predict_proba returned scores outside [0, 1]")

    threshold = model.threshold
    return [
        {
            "row": i,
            "label": "Attack" if score >= threshold else "Normal",
            "attack_probability": float(score),
            "risk_score": int(round(score * 100)),
            "attack_category": None,  # bonus multiclass, not available
            "top_features": None,  # bonus SHAP, not available
        }
        for i, score in enumerate(scores)
    ]
