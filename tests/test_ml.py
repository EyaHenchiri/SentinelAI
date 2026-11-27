import json

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ml.evaluate import false_positive_rate
from ml.metrics import apply_threshold, attack_scores, binary_metrics, family_recall
from ml.preprocessing import (
    ALL_COLUMNS,
    ATTACK_FAMILY,
    CATEGORICAL_COLUMNS,
    FEATURE_COLUMNS,
    NUMERIC_COLUMNS,
    build_preprocessor,
    load_raw,
    split_features_labels,
    split_train_validation,
    to_attack_category,
    to_binary_label,
    validate_features,
)
from ml.prepare_data import SAMPLE_PATH, SCHEMA_PATH
from ml.train import CONFIG_PATH, PIPELINE_PATH

# Two real KDDTrain+ rows (normal) plus a neptune-like attack row, raw 43-column format.
RAW_ROWS = [
    "0,tcp,ftp_data,SF,491,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,2,0.00,0.00,0.00,0.00,1.00,0.00,0.00,150,25,0.17,0.03,0.17,0.00,0.00,0.00,0.05,0.00,normal,20",
    "0,udp,other,SF,146,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,13,1,0.00,0.00,0.00,0.00,0.08,0.15,0.00,255,1,0.00,0.60,0.88,0.00,0.00,0.00,0.00,0.00,normal,15",
    "0,tcp,private,S0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,123,6,1.00,1.00,0.00,0.00,0.05,0.07,0.00,255,26,0.10,0.05,0.00,0.00,1.00,1.00,0.00,0.00,neptune.,19",
]


@pytest.fixture
def raw_file(tmp_path):
    path = tmp_path / "mini.txt"
    path.write_text("\n".join(RAW_ROWS) + "\n")
    return path


@pytest.fixture
def raw_df(raw_file):
    return load_raw(raw_file)


def test_feature_schema_has_41_unique_columns():
    assert len(FEATURE_COLUMNS) == 41
    assert len(set(FEATURE_COLUMNS)) == 41


def test_categorical_and_numeric_cover_all_features():
    assert set(CATEGORICAL_COLUMNS) | set(NUMERIC_COLUMNS) == set(FEATURE_COLUMNS)
    assert not set(CATEGORICAL_COLUMNS) & set(NUMERIC_COLUMNS)


def test_false_positive_rate():
    assert false_positive_rate(tn=90, fp=10) == 0.1
    assert false_positive_rate(tn=0, fp=0) == 0.0


def test_load_raw_names_43_columns_and_strips_label_dot(raw_df):
    assert list(raw_df.columns) == ALL_COLUMNS
    assert raw_df["label"].tolist() == ["normal", "normal", "neptune"]


def test_load_raw_rejects_wrong_width(tmp_path):
    path = tmp_path / "bad.txt"
    path.write_text("1,2,3\n")
    with pytest.raises(ValueError, match="expected 43 columns"):
        load_raw(path)


def test_label_mappings():
    labels = pd.Series(["normal", "neptune", "satan", "guess_passwd", "rootkit", "apache2"])
    assert to_binary_label(labels).tolist() == [0, 1, 1, 1, 1, 1]
    assert to_attack_category(labels).tolist() == ["normal", "DoS", "Probe", "R2L", "U2R", "DoS"]


def test_unknown_label_is_reported_not_guessed():
    with pytest.raises(ValueError, match="Unknown labels"):
        to_binary_label(pd.Series(["normal", "made_up_attack"]))


def test_family_mapping_uses_only_four_attack_families():
    assert set(ATTACK_FAMILY.values()) == {"DoS", "Probe", "R2L", "U2R"}


def test_label_and_difficulty_never_in_features(raw_df):
    X, y, fam = split_features_labels(raw_df)
    assert list(X.columns) == FEATURE_COLUMNS
    assert "label" not in X.columns and "difficulty" not in X.columns
    assert y.tolist() == [0, 0, 1]


def test_validate_features_reorders_and_drops_extra_columns(raw_df):
    shuffled = raw_df[list(reversed(ALL_COLUMNS))]
    X = validate_features(shuffled)
    assert list(X.columns) == FEATURE_COLUMNS
    assert len(X) == 3


def test_validate_features_rejects_missing_column(raw_df):
    with pytest.raises(ValueError, match="Missing columns"):
        validate_features(raw_df.drop(columns=["src_bytes"]))


def test_validate_features_rejects_duplicate_column(raw_df):
    X = raw_df[FEATURE_COLUMNS]
    dup = pd.concat([X, X[["duration"]]], axis=1)
    with pytest.raises(ValueError, match="Duplicate columns"):
        validate_features(dup)


@pytest.mark.parametrize("bad_value", [np.nan, np.inf, "abc"])
def test_validate_features_rejects_bad_numeric(raw_df, bad_value):
    X = raw_df[FEATURE_COLUMNS].astype(object)
    X.loc[0, "src_bytes"] = bad_value
    with pytest.raises(ValueError, match="src_bytes"):
        validate_features(X)


@pytest.mark.parametrize("col,value,msg", [
    ("src_bytes", -1, "non-negative integer"),
    ("src_bytes", 1.5, "non-negative integer"),
    ("serror_rate", 1.2, "between 0 and 1"),
])
def test_validate_features_rejects_out_of_range(raw_df, col, value, msg):
    X = raw_df[FEATURE_COLUMNS].astype(object)
    X.loc[0, col] = value
    with pytest.raises(ValueError, match=msg):
        validate_features(X)


def test_validate_features_rejects_empty_category_and_empty_file(raw_df):
    X = raw_df[FEATURE_COLUMNS].copy()
    X.loc[0, "service"] = " "
    with pytest.raises(ValueError, match="service"):
        validate_features(X)
    with pytest.raises(ValueError, match="No data rows"):
        validate_features(raw_df.iloc[0:0])


@pytest.mark.parametrize("scale", [True, False])
def test_preprocessor_handles_unknown_categories(raw_df, scale):
    X = raw_df[FEATURE_COLUMNS]
    pre = build_preprocessor(scale_numeric=scale).fit(X)
    n_out = pre.transform(X).shape[1]
    unseen = X.copy()
    unseen.loc[:, "service"] = "never_seen_service"
    out = pre.transform(unseen)
    assert out.shape == (3, n_out)


def test_binary_metrics_on_hand_checked_fixture():
    # TN=3, FP=1, FN=2, TP=4
    y_true = [0, 0, 0, 0, 1, 1, 1, 1, 1, 1]
    y_pred = [0, 0, 0, 1, 0, 0, 1, 1, 1, 1]
    m = binary_metrics(y_true, y_pred)
    assert m["confusion_matrix"] == {"tn": 3, "fp": 1, "fn": 2, "tp": 4}
    assert m["accuracy"] == pytest.approx(0.7)
    assert m["precision"] == pytest.approx(0.8)
    assert m["recall"] == pytest.approx(4 / 6)
    assert m["f1"] == pytest.approx(2 * 0.8 * (4 / 6) / (0.8 + 4 / 6))
    assert m["false_positive_rate"] == pytest.approx(0.25)
    assert m["sample_count"] == 10


def test_binary_metrics_zero_division_is_zero():
    m = binary_metrics([0, 0], [0, 0])
    assert m["precision"] == 0.0 and m["recall"] == 0.0 and m["f1"] == 0.0


def test_threshold_boundary_is_attack():
    assert apply_threshold(np.array([0.39, 0.4, 0.41]), 0.4).tolist() == [0, 1, 1]


def test_family_recall():
    fam = pd.Series(["normal", "DoS", "DoS", "R2L"])
    out = family_recall(fam, [0, 1, 0, 1])
    assert out == {"DoS": {"recall": 0.5, "support": 2}, "R2L": {"recall": 1.0, "support": 1}}


class _ReversedClasses:
    """Fake model whose classes_ are [1, 0] to check we never assume column order."""
    classes_ = np.array([1, 0])

    def predict_proba(self, X):
        return np.array([[0.9, 0.1]] * len(X))


def test_attack_scores_uses_classes_order():
    assert attack_scores(_ReversedClasses(), pd.DataFrame({"a": [1, 2]})).tolist() == [0.9, 0.9]


def test_split_is_deterministic_and_disjoint():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({c: rng.integers(0, 5, 200) for c in ALL_COLUMNS[:-2]})
    df["label"] = ["normal"] * 100 + ["neptune"] * 50 + ["satan"] * 30 + ["guess_passwd"] * 15 + ["rootkit"] * 5
    df["difficulty"] = 1
    a_train, a_val = split_train_validation(df)
    b_train, b_val = split_train_validation(df)
    assert a_val.index.equals(b_val.index)
    assert not set(a_train.index) & set(a_val.index)
    assert len(a_val) == 40


def test_saved_pipeline_round_trip(raw_df, tmp_path):
    X, y, _ = split_features_labels(raw_df)
    pipe = Pipeline([("preprocess", build_preprocessor()),
                     ("model", LogisticRegression(random_state=42))]).fit(X, y)
    path = tmp_path / "p.joblib"
    joblib.dump(pipe, path)
    loaded = joblib.load(path)
    np.testing.assert_allclose(attack_scores(loaded, X), attack_scores(pipe, X))
    assert list(loaded.classes_) == [0, 1]


def test_real_pipeline_scores_sample_if_trained():
    if not PIPELINE_PATH.exists() or not SAMPLE_PATH.exists():
        pytest.skip("run `python -m ml.train` first")
    pipe = joblib.load(PIPELINE_PATH)
    config = json.loads(CONFIG_PATH.read_text())
    sample = validate_features(pd.read_csv(SAMPLE_PATH))
    scores = attack_scores(pipe, sample)
    assert scores.shape == (len(sample),)
    assert ((scores >= 0) & (scores <= 1)).all()
    assert 0 < config["threshold"] < 1


def test_committed_schema_and_sample_match_feature_columns():
    if not SCHEMA_PATH.exists() or not SAMPLE_PATH.exists():
        pytest.skip("run `python -m ml.prepare_data` first")
    schema = json.loads(SCHEMA_PATH.read_text())
    assert schema["n_features"] == 41
    assert [f["name"] for f in schema["features"]] == FEATURE_COLUMNS
    assert {f["dtype"] for f in schema["features"]} == {"int", "float", "category"}
    sample = pd.read_csv(SAMPLE_PATH)
    assert list(sample.columns) == FEATURE_COLUMNS
    validate_features(sample)
