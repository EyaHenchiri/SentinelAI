"""Shared prediction interface. See docs/integration-contract.md section 3.

Owner: Person 2 (Full Stack) - implements loading and calling the artifacts.
Person 1 (AI/ML) guarantees the artifacts in models/ match the contract.
"""

from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
PIPELINE_PATH = MODELS_DIR / "pipeline.joblib"
MULTICLASS_PIPELINE_PATH = MODELS_DIR / "multiclass_pipeline.joblib"
CONFIG_PATH = MODELS_DIR / "config.json"
SCHEMA_PATH = MODELS_DIR / "schema.json"


def predict(df):
    """Predict on a DataFrame containing the 41 NSL-KDD feature columns.

    Returns a list of dicts, one per row:
        {"row", "label", "attack_probability", "risk_score", "attack_category"}

    Logic:
        p = pipeline.predict_proba(df[features])[:, 1]
        label = "Attack" if p >= config["threshold"] else "Normal"
        risk_score = round(p * 100)

    TODO(Person 2): load artifacts once (lazy), validate columns against
    schema.json, implement the logic above.
    """
    raise NotImplementedError("TODO: implement predict()")
