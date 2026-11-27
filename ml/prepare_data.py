"""Dataset checks, EDA summary, schema.json and the demo sample.

Owner: Person 1 (AI/ML).
Run: python -m ml.prepare_data

Uses KDDTrain+ only (never KDDTest+). Writes:
- models/schema.json        41 features, dtypes, categorical values seen in the training split
- data/sample.csv           small unlabeled demo file (41 features, header) from the validation split
- data/sample_labels.csv    ground truth for sample.csv (controlled checks only, never model input)
- data/processed/eda_summary.json
"""

import hashlib
import json
from pathlib import Path

import pandas as pd

from ml.preprocessing import (
    CATEGORICAL_COLUMNS,
    DIFFICULTY_COLUMN,
    FEATURE_COLUMNS,
    FLOAT_COLUMNS,
    LABEL_COLUMN,
    MODELS_DIR,
    NUMERIC_COLUMNS,
    PROCESSED_DIR,
    PROJECT_ROOT,
    RANDOM_STATE,
    TRAIN_FILE,
    load_raw,
    split_train_validation,
    to_attack_category,
)

SCHEMA_PATH = MODELS_DIR / "schema.json"
SAMPLE_PATH = PROJECT_ROOT / "data" / "sample.csv"
SAMPLE_LABELS_PATH = PROJECT_ROOT / "data" / "sample_labels.csv"
EDA_PATH = PROCESSED_DIR / "eda_summary.json"

# Rows per family in the demo sample (taken from the validation split).
SAMPLE_PER_FAMILY = {"normal": 10, "DoS": 4, "Probe": 3, "R2L": 2, "U2R": 1}


def sha256(path: Path) -> str:
    """SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_schema(train_df: pd.DataFrame) -> dict:
    """Schema in the format of docs/integration-contract.md (dtype: int | float | category)."""
    features = []
    for col in FEATURE_COLUMNS:
        if col in CATEGORICAL_COLUMNS:
            features.append(
                {"name": col, "dtype": "category", "values": sorted(train_df[col].unique().tolist())}
            )
        elif col in FLOAT_COLUMNS:
            features.append({"name": col, "dtype": "float"})
        else:
            features.append({"name": col, "dtype": "int"})
    return {"n_features": len(features), "features": features}


def eda_summary(df: pd.DataFrame, train_df: pd.DataFrame, val_df: pd.DataFrame) -> dict:
    """Facts about KDDTrain+ used for documentation (no test data involved)."""
    families = to_attack_category(df[LABEL_COLUMN])
    numeric = df[NUMERIC_COLUMNS]
    return {
        "file": TRAIN_FILE.name,
        "sha256": sha256(TRAIN_FILE),
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_feature_rows": int(df.duplicated(FEATURE_COLUMNS).sum()),
        "constant_features": [c for c in FEATURE_COLUMNS if df[c].nunique() == 1],
        "negative_numeric_columns": [c for c in NUMERIC_COLUMNS if (numeric[c] < 0).any()],
        "binary_counts": {
            "normal": int((families == "normal").sum()),
            "attack": int((families != "normal").sum()),
        },
        "family_counts": families.value_counts().to_dict(),
        "label_counts": df[LABEL_COLUMN].value_counts().to_dict(),
        "categorical_cardinality": {c: int(df[c].nunique()) for c in CATEGORICAL_COLUMNS},
        "numeric_max": {c: float(numeric[c].max()) for c in ["duration", "src_bytes", "dst_bytes"]},
        "difficulty_range": [int(df[DIFFICULTY_COLUMN].min()), int(df[DIFFICULTY_COLUMN].max())],
        "split": {
            "method": "train_test_split(test_size=0.2, stratify=family)",
            "random_state": RANDOM_STATE,
            "train_rows": int(len(train_df)),
            "validation_rows": int(len(val_df)),
            "train_family_counts": to_attack_category(train_df[LABEL_COLUMN]).value_counts().to_dict(),
            "validation_family_counts": to_attack_category(val_df[LABEL_COLUMN]).value_counts().to_dict(),
        },
    }


def build_sample(val_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pick a small mixed sample from the validation split. Returns (features, labels)."""
    families = to_attack_category(val_df[LABEL_COLUMN])
    parts = [
        val_df[families == fam].sample(n=n, random_state=RANDOM_STATE)
        for fam, n in SAMPLE_PER_FAMILY.items()
    ]
    sample = pd.concat(parts).sample(frac=1, random_state=RANDOM_STATE)
    labels = pd.DataFrame(
        {
            "row": range(len(sample)),
            "label": sample[LABEL_COLUMN].to_numpy(),
            "family": to_attack_category(sample[LABEL_COLUMN]).to_numpy(),
        }
    )
    return sample[FEATURE_COLUMNS].reset_index(drop=True), labels


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    df = load_raw(TRAIN_FILE)
    train_df, val_df = split_train_validation(df)

    write_json(SCHEMA_PATH, build_schema(train_df))
    summary = eda_summary(df, train_df, val_df)
    write_json(EDA_PATH, summary)

    sample, labels = build_sample(val_df)
    sample.to_csv(SAMPLE_PATH, index=False)
    labels.to_csv(SAMPLE_LABELS_PATH, index=False)

    print(f"KDDTrain+: {summary['rows']} rows, sha256={summary['sha256']}")
    print(f"Families: {summary['family_counts']}")
    print(f"Split: train={summary['split']['train_rows']} validation={summary['split']['validation_rows']}")
    print(f"Validation families: {summary['split']['validation_family_counts']}")
    print(f"Wrote {SCHEMA_PATH.relative_to(PROJECT_ROOT)}, {SAMPLE_PATH.relative_to(PROJECT_ROOT)} "
          f"({len(sample)} rows), {SAMPLE_LABELS_PATH.relative_to(PROJECT_ROOT)}, "
          f"{EDA_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
