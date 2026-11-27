from ml.evaluate import false_positive_rate
from ml.preprocessing import CATEGORICAL_COLUMNS, FEATURE_COLUMNS, NUMERIC_COLUMNS


def test_feature_schema_has_41_unique_columns():
    assert len(FEATURE_COLUMNS) == 41
    assert len(set(FEATURE_COLUMNS)) == 41


def test_categorical_and_numeric_cover_all_features():
    assert set(CATEGORICAL_COLUMNS) | set(NUMERIC_COLUMNS) == set(FEATURE_COLUMNS)
    assert not set(CATEGORICAL_COLUMNS) & set(NUMERIC_COLUMNS)


def test_false_positive_rate():
    assert false_positive_rate(tn=90, fp=10) == 0.1
    assert false_positive_rate(tn=0, fp=0) == 0.0


# TODO(Person 1): test preprocessing on a tiny in-memory sample
# TODO(Person 1): test that the saved pipeline loads and predicts on schema-valid input
