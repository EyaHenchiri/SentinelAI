"""Shared prediction interface. See docs/integration-contract.md sections 1, 3 and 4.

Owner: Person 2 (Full Stack) - implements loading and calling the artifacts.
Person 1 (AI/ML) guarantees the artifacts in models/ match the contract.

Startup (`init_model()`), in this order, never raising:
1. v1 bundle (pipeline.joblib + config.json + schema.json) from MODELS_DIR (default models/).
   If models/manifest.json is there, pipeline.joblib's SHA-256 is checked BEFORE loading it.
2. The ML hybrid detector (ml.detector.HybridDetector), which adds status, family, novelty and
   SHAP. Its v2 files are checked here before it loads them:
   - a v2 file is ABSENT          -> v1_fallback: the v1 bundle alone answers (label and score
                                     are the same v1 values), /health says why;
   - a v2 file has a WRONG HASH   -> nothing is loaded at all (v1 included): /predict answers 503;
   - MODELS_DIR points elsewhere  -> v1_fallback (the detector only reads models/), logged.
Modes in /health: "hybrid" (SENTINEL_NOVELTY=1), "v1_only" (SENTINEL_NOVELTY=0), "v1_fallback".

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
V2_DIR = DEFAULT_MODELS_DIR / "v2"  # where ml.detector.HybridDetector reads its files (fixed in ml/)
ATTACK_CLASS = 1  # binary target: 0 = Normal, 1 = Attack
VALID_DTYPES = {"int", "float", "category"}
MAX_EXPLAINED = 200  # SHAP rows per upload (detected attacks first, then suspicious rows)

HYBRID, V1_ONLY, V1_FALLBACK = "hybrid", "v1_only", "v1_fallback"


class ModelLoadError(Exception):
    """The model bundle is missing or inconsistent. The message says why."""


class ModelIntegrityError(ModelLoadError):
    """A model file exists but its SHA-256 does not match its manifest: never load it."""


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
_detector: Any = None  # ml.detector.HybridDetector, or a test double with .analyze()
_mode: str | None = None
_error: str | None = None


# --- paths --------------------------------------------------------------------


def models_dir() -> Path:
    """Artifact folder: env var MODELS_DIR (relative paths start at the project root)."""
    path = Path(os.getenv("MODELS_DIR", str(DEFAULT_MODELS_DIR)))
    return path if path.is_absolute() else PROJECT_ROOT / path


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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

    Only load joblib files from a trusted source: unpickling can run code. When manifest.json
    is present, its pipeline_sha256 must match before anything is unpickled.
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

    sha256 = file_sha256(paths["pipeline.joblib"])
    manifest_path = directory / "manifest.json"
    if manifest_path.is_file():
        try:
            expected = json.loads(manifest_path.read_text(encoding="utf-8")).get("pipeline_sha256")
        except (OSError, ValueError) as exc:
            raise ModelLoadError(f"cannot read manifest.json: {exc}") from None
        if expected and expected != sha256:
            raise ModelIntegrityError("pipeline.joblib SHA-256 does not match manifest.json; refusing to load it")
    try:
        pipeline = joblib.load(paths["pipeline.joblib"])
    except Exception as exc:  # any unpickling problem (version mismatch, corrupt file, ...)
        raise ModelLoadError(f"cannot load pipeline.joblib: {type(exc).__name__}: {exc}") from None
    return build_model(pipeline, config, schema, sha256)


def v2_files(v2_dir: Path, novelty: bool) -> dict[str, str]:
    """{file name: expected SHA-256} the hybrid detector will load. Raises ModelLoadError."""
    try:
        manifest = json.loads((v2_dir / "manifest.json").read_text(encoding="utf-8"))
        files = {manifest["artifacts"]["multiclass"]["file"]: manifest["artifacts"]["multiclass"]["sha256"]}
        if novelty:
            cfg = json.loads((v2_dir / "novelty_config.json").read_text(encoding="utf-8"))
            files[cfg["iforest_file"]] = cfg["iforest_sha256"]
    except (OSError, ValueError, KeyError) as exc:
        raise ModelLoadError(f"cannot read the v2 manifests in {v2_dir}: {exc}") from None
    return files


def check_v2_files(v2_dir: Path, novelty: bool) -> list[str]:
    """Names of absent v2 files. Raises ModelIntegrityError if a present file has a wrong hash."""
    absent = []
    for name, expected in v2_files(v2_dir, novelty).items():
        path = v2_dir / name
        if not path.is_file():
            absent.append(name)
        elif file_sha256(path) != expected:
            raise ModelIntegrityError(f"models/v2/{name} SHA-256 does not match its manifest; refusing to load it")
    return absent


def novelty_from_env() -> bool:
    """SENTINEL_NOVELTY, read exactly as ml.detector reads it (1 by default)."""
    from ml.detector import novelty_enabled_from_env

    return novelty_enabled_from_env()


def init_model(v2_dir: Path | None = None) -> str:
    """Load everything at startup. Never raises; returns a message for the logs."""
    global _model, _detector, _mode, _error
    _model, _detector, _mode, _error = None, None, None, None
    v2_dir = v2_dir or V2_DIR
    try:
        model = load_model()
    except ModelLoadError as exc:
        _error = str(exc)
        return f"Model NOT loaded ({exc}). /predict will answer 503."

    try:
        novelty = novelty_from_env()
    except ValueError as exc:
        _error = str(exc)
        return f"Model NOT loaded ({exc}). /predict will answer 503."

    if models_dir().resolve() != DEFAULT_MODELS_DIR.resolve():
        _model, _mode = model, V1_FALLBACK
        _error = (f"MODELS_DIR points to {models_dir()}, but the hybrid detector only reads {DEFAULT_MODELS_DIR}; "
                  "running the v1 model alone. Unset MODELS_DIR to use the hybrid detector.")
        return f"WARNING: {_error}"

    try:
        absent = check_v2_files(v2_dir, novelty)
    except ModelIntegrityError as exc:
        _error = str(exc)
        return f"Model NOT loaded ({exc}). /predict will answer 503."
    except ModelLoadError as exc:
        _model, _mode, _error = model, V1_FALLBACK, f"{exc}; running the v1 model alone."
        return f"WARNING: {_error}"
    if absent:
        _model, _mode = model, V1_FALLBACK
        _error = f"missing in models/v2: {', '.join(absent)}; running the v1 model alone."
        return f"WARNING: {_error}"

    try:
        from ml.detector import HybridDetector

        detector = HybridDetector(novelty=novelty)
    except Exception as exc:  # the detector re-checks every hash; any failure means: load nothing
        _error = f"hybrid detector could not start: {type(exc).__name__}: {exc}"
        return f"Model NOT loaded ({_error}). /predict will answer 503."
    if detector.v1_sha256 != model.sha256 or float(detector.threshold) != model.threshold:
        _error = "the hybrid detector's v1 model differs from the API's pipeline.joblib/config.json"
        return f"Model NOT loaded ({_error}). /predict will answer 503."

    _model, _detector = model, detector
    _mode = HYBRID if detector.novelty_enabled else V1_ONLY
    return (f"Model loaded: {model.name}, threshold {model.threshold}, pipeline.joblib SHA-256 {model.sha256}, "
            f"mode {_mode}")


def set_model(model: LoadedModel | None, detector: Any = None, mode: str | None = None) -> None:
    """Replace the current model (tests inject fakes; None unloads)."""
    global _model, _detector, _mode, _error
    _model, _detector, _error = model, detector, None
    _mode = mode or ((HYBRID if getattr(detector, "novelty_enabled", True) else V1_ONLY) if detector else
                     (V1_ONLY if model else None))


def get_model() -> LoadedModel | None:
    return _model


def model_loaded() -> bool:
    return _model is not None


def model_mode() -> str | None:
    return _mode


def model_error() -> str | None:
    return _error


# --- prediction ---------------------------------------------------------------


def predict(df: pd.DataFrame) -> list[dict]:
    """Predict on a DataFrame containing the 41 NSL-KDD feature columns.

    Returns one dict per row, in input order, with the contract keys
        {"row", "label", "attack_probability", "risk_score", "attack_category", "top_features"}
    and, through the hybrid detector, the optional keys of contract section 3.
    label = "Attack" if score >= threshold else "Normal" (score not rounded before comparing).
    """
    model = _model
    if model is None:
        raise ModelNotLoadedError("no model loaded")
    if _detector is not None:
        return _predict_hybrid(df, model)

    proba = np.asarray(model.pipeline.predict_proba(df[model.feature_names]))  # one call for the batch
    if proba.ndim != 2 or proba.shape[0] != len(df):
        raise RuntimeError(f"predict_proba returned shape {proba.shape} for {len(df)} rows")
    scores = proba[:, model.attack_index].astype(float)
    _check_scores(scores)

    threshold = model.threshold
    return [
        {
            "row": i,
            "label": "Attack" if score >= threshold else "Normal",
            "attack_probability": float(score),
            "risk_score": int(round(score * 100)),
            "attack_category": None,  # needs the hybrid detector's multiclass model
            "top_features": None,  # needs the hybrid detector's SHAP explainer
        }
        for i, score in enumerate(scores)
    ]


def _predict_hybrid(df: pd.DataFrame, model: LoadedModel) -> list[dict]:
    rows = _detector.analyze(df[model.feature_names].reset_index(drop=True), explain=True,
                             max_explained=MAX_EXPLAINED)
    if len(rows) != len(df) or [r["row"] for r in rows] != list(range(len(df))):
        raise RuntimeError("the hybrid detector returned rows that do not match the upload")
    scores = np.array([r["attack_probability"] for r in rows], dtype=float)
    _check_scores(scores)
    for r, score in zip(rows, scores):  # label stays the frozen v1 decision
        if r["label"] != ("Attack" if score >= model.threshold else "Normal"):
            raise RuntimeError("the hybrid detector's label differs from the v1 threshold rule")
    return rows


def _check_scores(scores: np.ndarray) -> None:
    if not np.all(np.isfinite(scores)) or (len(scores) and (scores.min() < 0 or scores.max() > 1)):
        raise RuntimeError("model returned scores outside [0, 1]")
