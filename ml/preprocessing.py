"""Data loading and preprocessing for NSL-KDD.

Owner: Person 1 (AI/ML).

Leakage rules (MANDATORY):
- Fit every transformer (encoders, scalers) ONLY on the training split,
  inside a scikit-learn Pipeline, so the same fitted steps are saved with the model.
- KDDTest+ is loaded ONLY by ml/evaluate.py for the final evaluation.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"

TRAIN_FILE = RAW_DIR / "KDDTrain+.txt"
TEST_FILE = RAW_DIR / "KDDTest+.txt"
TEST21_FILE = RAW_DIR / "KDDTest-21.txt"

RANDOM_STATE = 42

# The 41 NSL-KDD input features, in file order.
FEATURE_COLUMNS = [
    "duration", "protocol_type", "service", "flag", "src_bytes", "dst_bytes",
    "land", "wrong_fragment", "urgent", "hot", "num_failed_logins", "logged_in",
    "num_compromised", "root_shell", "su_attempted", "num_root",
    "num_file_creations", "num_shells", "num_access_files", "num_outbound_cmds",
    "is_host_login", "is_guest_login", "count", "srv_count", "serror_rate",
    "srv_serror_rate", "rerror_rate", "srv_rerror_rate", "same_srv_rate",
    "diff_srv_rate", "srv_diff_host_rate", "dst_host_count", "dst_host_srv_count",
    "dst_host_same_srv_rate", "dst_host_diff_srv_rate",
    "dst_host_same_src_port_rate", "dst_host_srv_diff_host_rate",
    "dst_host_serror_rate", "dst_host_srv_serror_rate", "dst_host_rerror_rate",
    "dst_host_srv_rerror_rate",
]
CATEGORICAL_COLUMNS = ["protocol_type", "service", "flag"]
NUMERIC_COLUMNS = [c for c in FEATURE_COLUMNS if c not in CATEGORICAL_COLUMNS]
# Verified on KDDTrain+: every "*_rate" column is a float in [0, 1]; all other
# numeric columns are non-negative integers.
FLOAT_COLUMNS = [c for c in NUMERIC_COLUMNS if c.endswith("_rate")]
INT_COLUMNS = [c for c in NUMERIC_COLUMNS if c not in FLOAT_COLUMNS]

# Raw files have 43 columns: 41 features + label + difficulty level.
LABEL_COLUMN = "label"
DIFFICULTY_COLUMN = "difficulty"
ALL_COLUMNS = FEATURE_COLUMNS + [LABEL_COLUMN, DIFFICULTY_COLUMN]

assert len(FEATURE_COLUMNS) == 41

NORMAL_LABEL = "normal"
FAMILIES = ["normal", "DoS", "Probe", "R2L", "U2R"]

# Standard NSL-KDD attack taxonomy (DARPA 1998/1999 categories), including the
# attack names that appear only in KDDTest+ / KDDTest-21.
ATTACK_FAMILY = {
    # DoS: service disruption
    "back": "DoS", "land": "DoS", "neptune": "DoS", "pod": "DoS", "smurf": "DoS",
    "teardrop": "DoS", "apache2": "DoS", "mailbomb": "DoS", "processtable": "DoS",
    "udpstorm": "DoS",
    # Probe: reconnaissance
    "ipsweep": "Probe", "nmap": "Probe", "portsweep": "Probe", "satan": "Probe",
    "mscan": "Probe", "saint": "Probe",
    # R2L: unauthorized remote access
    "ftp_write": "R2L", "guess_passwd": "R2L", "imap": "R2L", "multihop": "R2L",
    "phf": "R2L", "spy": "R2L", "warezclient": "R2L", "warezmaster": "R2L",
    "named": "R2L", "sendmail": "R2L", "snmpgetattack": "R2L", "snmpguess": "R2L",
    "worm": "R2L", "xlock": "R2L", "xsnoop": "R2L",
    # U2R: privilege escalation
    "buffer_overflow": "U2R", "loadmodule": "U2R", "perl": "U2R", "rootkit": "U2R",
    "httptunnel": "U2R", "ps": "U2R", "sqlattack": "U2R", "xterm": "U2R",
}


def load_raw(path: Path) -> pd.DataFrame:
    """Load a raw headerless NSL-KDD file (43 columns) into a named DataFrame.

    Trailing '.' on labels (KDD99 style) is stripped. Raises ValueError if the
    file does not have exactly 43 columns.
    """
    df = pd.read_csv(path, header=None)
    if df.shape[1] != len(ALL_COLUMNS):
        raise ValueError(
            f"{Path(path).name}: expected {len(ALL_COLUMNS)} columns, got {df.shape[1]}"
        )
    df.columns = ALL_COLUMNS
    df[LABEL_COLUMN] = df[LABEL_COLUMN].astype(str).str.strip().str.rstrip(".")
    return df


def _check_known_labels(labels: pd.Series) -> None:
    known = set(ATTACK_FAMILY) | {NORMAL_LABEL}
    unknown = sorted(set(labels) - known)
    if unknown:
        raise ValueError(f"Unknown labels (no family mapping): {unknown}")


def to_binary_label(labels: pd.Series) -> pd.Series:
    """Map raw attack names to 0 (normal) / 1 (attack). Unknown names raise."""
    _check_known_labels(labels)
    return (labels != NORMAL_LABEL).astype(int)


def to_attack_category(labels: pd.Series) -> pd.Series:
    """Map raw attack names to normal / DoS / Probe / R2L / U2R. Unknown names raise."""
    _check_known_labels(labels)
    return labels.map(lambda name: NORMAL_LABEL if name == NORMAL_LABEL else ATTACK_FAMILY[name])


def split_features_labels(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Return (X with the 41 features, binary y, family labels). Label/difficulty never in X."""
    X = df[FEATURE_COLUMNS].copy()
    return X, to_binary_label(df[LABEL_COLUMN]), to_attack_category(df[LABEL_COLUMN])


def split_train_validation(
    df: pd.DataFrame, test_size: float = 0.2
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split raw KDDTrain+ rows into train / validation (80/20, fixed seed).

    Stratified on attack family (normal/DoS/Probe/R2L/U2R) so the rare R2L and
    U2R families are represented in validation; this also keeps the
    normal/attack ratio. Must be called before fitting anything.
    """
    from sklearn.model_selection import train_test_split

    families = to_attack_category(df[LABEL_COLUMN])
    train_df, val_df = train_test_split(
        df, test_size=test_size, random_state=RANDOM_STATE, stratify=families
    )
    return train_df, val_df


def validate_features(df: pd.DataFrame) -> pd.DataFrame:
    """Check a DataFrame at the ML boundary and return the 41 features in canonical order.

    - Missing or duplicate feature columns -> ValueError.
    - Extra columns (e.g. label, difficulty) are dropped.
    - Numeric columns must be finite numbers: int columns non-negative integers,
      "*_rate" columns in [0, 1]. Categorical columns must be non-empty strings.
    Unknown category values are allowed (the encoder ignores them).
    """
    duplicated = sorted({c for c in df.columns if list(df.columns).count(c) > 1})
    if duplicated:
        raise ValueError(f"Duplicate columns: {duplicated}")
    missing = [c for c in FEATURE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if len(df) == 0:
        raise ValueError("No data rows")

    X = df[FEATURE_COLUMNS].copy()
    problems = []
    for col in NUMERIC_COLUMNS:
        values = pd.to_numeric(X[col], errors="coerce")
        arr = values.to_numpy(dtype=float)
        bad = ~np.isfinite(arr)
        if bad.any():
            problems.append(f"{col}: {int(bad.sum())} non-numeric/missing/infinite value(s)")
        else:
            if col in INT_COLUMNS and ((arr < 0) | (arr != np.floor(arr))).any():
                problems.append(f"{col}: must be a non-negative integer")
            if col in FLOAT_COLUMNS and ((arr < 0) | (arr > 1)).any():
                problems.append(f"{col}: must be between 0 and 1")
        X[col] = values
    for col in CATEGORICAL_COLUMNS:
        values = X[col].astype("string").str.strip()
        bad = values.isna() | (values == "")
        if bad.any():
            problems.append(f"{col}: {int(bad.sum())} empty value(s)")
        X[col] = values.astype(object)
    if problems:
        raise ValueError("Invalid values: " + "; ".join(problems))
    return X


def build_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    """Return an unfitted ColumnTransformer.

    One-hot encodes the 3 categorical columns (unknown categories -> all zeros).
    Numeric columns are standardized (for linear models) or passed through
    unchanged (tree models do not need scaling).
    """
    numeric = StandardScaler() if scale_numeric else "passthrough"
    return ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
            ("num", numeric, NUMERIC_COLUMNS),
        ],
        sparse_threshold=0.3,
    )
