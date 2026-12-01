"""Tests for ml/novelty.py (no dataset needed)."""
import numpy as np
import pandas as pd

from ml.novelty import (hybrid_status, iforest_pipeline, novelty_scores, split_normals,
                        threshold_for_budget)
from ml.preprocessing import FEATURE_COLUMNS, FLOAT_COLUMNS


def test_threshold_respects_budget_alone():
    nov = np.arange(1000, dtype=float)  # 0..999
    t = threshold_for_budget(nov, np.zeros(1000, int), 0.01)
    assert np.sum(nov > t) == 10  # exactly 1% flagged


def test_threshold_accounts_for_classifier_false_positives():
    nov = np.arange(1000, dtype=float)
    base = np.zeros(1000, int)
    base[:4] = 1  # classifier already flags 4 normals (low novelty ones)
    t = threshold_for_budget(nov, base, 0.01)
    total = np.sum((base == 1) | (nov > t))
    assert total <= 10 and total == 10


def test_threshold_is_inf_when_classifier_uses_whole_budget():
    base = np.ones(100, int)
    assert threshold_for_budget(np.arange(100.0), base, 0.01) == float("inf")


def test_hybrid_status_three_states():
    status = hybrid_status(np.array([1, 0, 0, 1]), np.array([0.1, 0.9, 0.1, 0.9]), 0.5)
    assert status.tolist() == [1, 2, 0, 1]  # classifier wins; anomaly-only -> suspicious


def test_split_normals_is_deterministic_and_disjoint():
    idx = np.arange(101)
    a1, b1 = split_normals(idx)
    a2, b2 = split_normals(idx)
    assert np.array_equal(a1, a2) and np.array_equal(b1, b2)
    assert not set(a1) & set(b1) and len(a1) + len(b1) == 101


def _rows(n, rng):
    data = {c: np.zeros(n, dtype=int) for c in FEATURE_COLUMNS}
    for c in FLOAT_COLUMNS:
        data[c] = rng.random(n) * 0.05
    data.update(protocol_type=["tcp"] * n, service=["http"] * n, flag=["SF"] * n,
                src_bytes=rng.integers(200, 400, n), dst_bytes=rng.integers(1000, 5000, n),
                count=rng.integers(1, 5, n), logged_in=np.ones(n, dtype=int))
    return pd.DataFrame(data)[FEATURE_COLUMNS]


def test_iforest_scores_flood_like_outlier_higher():
    rng = np.random.default_rng(0)
    normal = _rows(500, rng)
    pipe = iforest_pipeline().fit(normal)
    outlier = _rows(1, rng)
    outlier.loc[0, ["src_bytes", "dst_bytes", "count", "logged_in"]] = [0, 0, 500, 0]
    outlier.loc[0, ["serror_rate", "dst_host_serror_rate"]] = [1.0, 1.0]
    outlier.loc[0, "flag"] = "S0"
    assert novelty_scores(pipe, outlier)[0] > np.max(novelty_scores(pipe, normal))
