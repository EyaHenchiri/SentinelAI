"""Data loading and preprocessing for NSL-KDD.

Owner: Person 1 (AI/ML).

Leakage rules (MANDATORY):
- Fit every transformer (encoders, scalers) ONLY on the training split,
  inside a scikit-learn Pipeline, so the same fitted steps are saved with the model.
- KDDTest+ is loaded ONLY by ml/evaluate.py for the final evaluation.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"

TRAIN_FILE = RAW_DIR / "KDDTrain+.txt"
TEST_FILE = RAW_DIR / "KDDTest+.txt"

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

# Raw files have 43 columns: 41 features + label + difficulty level.
LABEL_COLUMN = "label"
DIFFICULTY_COLUMN = "difficulty"
ALL_COLUMNS = FEATURE_COLUMNS + [LABEL_COLUMN, DIFFICULTY_COLUMN]

assert len(FEATURE_COLUMNS) == 41


def load_raw(path: Path):
    """Load a raw NSL-KDD file into a DataFrame with named columns.

    TODO(Person 1): pd.read_csv(path, header=None, names=ALL_COLUMNS).
    """
    raise NotImplementedError("TODO: implement load_raw")


def to_binary_label(labels):
    """Map raw attack names to 0 (normal) / 1 (attack).

    TODO(Person 1): (labels != "normal").astype(int)
    """
    raise NotImplementedError("TODO: implement to_binary_label")


def to_attack_category(labels):
    """Bonus: map raw attack names to normal / DoS / Probe / R2L / U2R.

    TODO(Person 1): build the attack-name -> category mapping.
    Note: KDDTest+ contains attack names that never appear in KDDTrain+.
    """
    raise NotImplementedError("TODO: implement to_attack_category")


def build_preprocessor():
    """Return an unfitted ColumnTransformer.

    TODO(Person 1): OneHotEncoder(handle_unknown="ignore") on CATEGORICAL_COLUMNS,
    StandardScaler on NUMERIC_COLUMNS.
    """
    raise NotImplementedError("TODO: implement build_preprocessor")
