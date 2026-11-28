"""Isolation Forest novelty detector + hybrid XGBoost/IForest experiments (KDDTrain+ only).

Owner: Person 1 (AI/ML).
Run:   python -m ml.novelty      (needs python -m ml.generalization first)

Protocol: docs/v2_test_protocol.md (written before this experiment was run).
- IForest is fitted on NORMAL rows of the train split only.
- Thresholds use only half A of the validation normal rows; FPR is reported on half B.
- LOAO/LOFO reuse the per-fold XGBoost scores saved by ml.generalization; held-out
  attack rows are never used to choose a threshold.
Writes: models/v2/novelty_iforest.joblib (git-ignored), models/v2/novelty_config.json,
        models/v2/hybrid_experiments.json
"""

import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder

from ml.generalization import SCORES_PATH, clopper_pearson, rate
from ml.metrics import apply_threshold, attack_scores
from ml.prepare_data import sha256, write_json
from ml.preprocessing import (
    CATEGORICAL_COLUMNS,
    FAMILIES,
    FEATURE_COLUMNS,
    LABEL_COLUMN,
    MODELS_DIR,
    NORMAL_LABEL,
    NUMERIC_COLUMNS,
    PROJECT_ROOT,
    RANDOM_STATE,
    TRAIN_FILE,
    load_raw,
    split_train_validation,
    to_attack_category,
)

V2_DIR = MODELS_DIR / "v2"
IFOREST_PATH = V2_DIR / "novelty_iforest.joblib"
NOVELTY_CONFIG_PATH = V2_DIR / "novelty_config.json"
HYBRID_PATH = V2_DIR / "hybrid_experiments.json"
OFFICIAL_BUDGET = 0.01
BUDGETS = [0.005, 0.01, 0.02]
MIN_GAIN = 0.05  # pre-registered: 5 percentage points macro gain
ATTACK_FAMILIES = [f for f in FAMILIES if f != "normal"]


def iforest_pipeline() -> Pipeline:
    """Unfitted novelty pipeline: log1p on numeric (heavy tails), one-hot categoricals."""
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLUMNS),
        ("num", FunctionTransformer(np.log1p), NUMERIC_COLUMNS),
    ], sparse_threshold=0.0)
    model = IsolationForest(n_estimators=200, max_samples=256, random_state=RANDOM_STATE, n_jobs=-1)
    return Pipeline([("preprocess", pre), ("model", model)])


def novelty_scores(pipe: Pipeline, X: pd.DataFrame) -> np.ndarray:
    """Higher = more unusual compared with the normal training traffic."""
    return -pipe.score_samples(X[FEATURE_COLUMNS])


def threshold_for_budget(novelty_normal: np.ndarray, base_flags: np.ndarray, budget: float) -> float:
    """Smallest t such that FPR(base OR novelty > t) on these normal rows <= budget.

    base_flags = rows already flagged by the classifier (all zeros for IForest alone).
    Returns +inf if the classifier alone already uses the whole budget.
    """
    n = len(novelty_normal)
    allowed = int(np.floor(budget * n)) - int(np.sum(base_flags))
    free = np.sort(novelty_normal[base_flags == 0])[::-1]
    if allowed <= 0 or len(free) == 0:
        return float("inf")
    if allowed >= len(free):
        return float(free[-1]) - 1e-12
    return float(free[allowed])  # strictly greater than the (allowed+1)-th largest


def hybrid_status(xgb_flag: np.ndarray, novelty: np.ndarray, t_if: float) -> np.ndarray:
    """0 = Normal Activity, 1 = Detected Attack (classifier), 2 = Suspicious Unknown Activity."""
    xgb_flag = np.asarray(xgb_flag).astype(bool)
    anomalous = np.asarray(novelty) > t_if
    return np.where(xgb_flag, 1, np.where(anomalous, 2, 0))


def split_normals(val_normal_index: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fixed 50/50 split of validation normal rows into half A (thresholds) and B (report)."""
    rng = np.random.default_rng(RANDOM_STATE)
    perm = rng.permutation(len(val_normal_index))
    half = len(perm) // 2
    return np.sort(perm[:half]), np.sort(perm[half:])


def _fpr(flags: np.ndarray) -> dict:
    r = rate(flags)
    return {"rate": r["rate"], "fp": r["detected"], "n_normal": r["n"], "ci95": r["ci95"]}


def evaluate_group(xgb_held, nov_held, xgb_normal, nov_normal, half_a, half_b, threshold, budget):
    """XGB alone vs IForest alone vs hybrid for one held-out group at one budget."""
    xgb_flag_n = apply_threshold(xgb_normal, threshold)
    t_h = threshold_for_budget(nov_normal[half_a], xgb_flag_n[half_a], budget)
    t_i = threshold_for_budget(nov_normal[half_a], np.zeros(len(half_a), int), budget)
    xgb_flag_h = apply_threshold(xgb_held, threshold)
    hyb_h = (hybrid_status(xgb_flag_h, nov_held, t_h) > 0).astype(int)
    if_h = (nov_held > t_i).astype(int)
    hyb_n = (hybrid_status(xgb_flag_n, nov_normal, t_h) > 0).astype(int)
    return {
        "xgb": {"detection": rate(xgb_flag_h), "fpr_half_b": _fpr(xgb_flag_n[half_b])},
        "iforest": {"detection": rate(if_h), "fpr_half_b": _fpr((nov_normal[half_b] > t_i).astype(int)),
                    "threshold": t_i},
        "hybrid": {"detection": rate(hyb_h), "fpr_half_b": _fpr(hyb_n[half_b]), "threshold": t_h,
                   "added_by_iforest": int(hyb_h.sum() - xgb_flag_h.sum())},
    }


def macro_gain(results: list[dict]) -> float:
    return float(np.mean([r["hybrid"]["detection"]["rate"] - r["xgb"]["detection"]["rate"] for r in results]))


def main() -> None:
    from ml.train_v2 import load_v1_frozen

    threshold = json.loads((MODELS_DIR / "config.json").read_text())["threshold"]
    df = load_raw(TRAIN_FILE)
    train_df, val_df = split_train_validation(df)
    scores = np.load(SCORES_PATH)
    val_normal_index = scores["val_normal_index"]
    assert np.array_equal(val_normal_index, val_df.index[val_df[LABEL_COLUMN] == NORMAL_LABEL].to_numpy())
    half_a, half_b = split_normals(val_normal_index)

    # Fit IForest on normal rows of the TRAIN split only.
    normals = train_df[train_df[LABEL_COLUMN] == NORMAL_LABEL]
    t0 = time.perf_counter()
    iforest = iforest_pipeline().fit(normals[FEATURE_COLUMNS])
    fit_s = time.perf_counter() - t0
    nov_all = pd.Series(novelty_scores(iforest, df), index=df.index)
    nov_normal = nov_all.loc[val_normal_index].to_numpy()
    print(f"IForest fitted on {len(normals)} normal train rows in {fit_s:.1f}s")

    out = {"protocol": "docs/v2_test_protocol.md", "developed_after_observing_v1_test_results": True,
           "xgb_threshold": threshold, "half_a_normals": len(half_a), "half_b_normals": len(half_b),
           "budgets": {}}
    for budget in BUDGETS:
        block = {}
        for kind in ["loao", "lofo"]:
            groups = sorted({k.split("|")[1] for k in scores.files if k.startswith(kind + "|")})
            res = []
            for g in groups:
                idx = scores[f"{kind}|{g}|held_index"]
                r = evaluate_group(scores[f"{kind}|{g}|held_scores"], nov_all.loc[idx].to_numpy(),
                                   scores[f"{kind}|{g}|normal_scores"], nov_normal, half_a, half_b,
                                   threshold, budget)
                fam = to_attack_category(df.loc[idx[:1], LABEL_COLUMN]).iloc[0] if kind == "loao" else g
                res.append({"held_out": g, "family": fam, **r})
            block[kind] = {"per_group": res, "macro_gain_hybrid_vs_xgb": macro_gain(res),
                           "chart": [{"held_out": r["held_out"], "family": r["family"],
                                      "n": r["xgb"]["detection"]["n"],
                                      "xgb": r["xgb"]["detection"]["rate"],
                                      "iforest": r["iforest"]["detection"]["rate"],
                                      "hybrid": r["hybrid"]["detection"]["rate"]} for r in res]}
        out["budgets"][str(budget)] = block

    # Deployable configuration at the official budget, with the frozen v1 model.
    v1, _, v1_hash = load_v1_frozen()
    xgb_val_normal = attack_scores(v1, df.loc[val_normal_index, FEATURE_COLUMNS])
    xgb_flag_n = apply_threshold(xgb_val_normal, threshold)
    t_official = threshold_for_budget(nov_normal[half_a], xgb_flag_n[half_a], OFFICIAL_BUDGET)
    hyb_b = (hybrid_status(xgb_flag_n[half_b], nov_normal[half_b], t_official) > 0).astype(int)
    official_fpr_b = _fpr(hyb_b)

    official = out["budgets"][str(OFFICIAL_BUDGET)]
    gain_loao, gain_lofo = official["loao"]["macro_gain_hybrid_vs_xgb"], official["lofo"]["macro_gain_hybrid_vs_xgb"]
    recommend = (gain_loao >= MIN_GAIN or gain_lofo >= MIN_GAIN) and official_fpr_b["rate"] <= OFFICIAL_BUDGET
    out["decision"] = {
        "rule": "macro gain >= 5 pp in LOAO or LOFO, and hybrid FPR on half B <= 1% (pre-registered)",
        "loao_macro_gain": gain_loao, "lofo_macro_gain": gain_lofo,
        "deployed_hybrid_fpr_half_b": official_fpr_b,
        "recommend_hybrid": bool(recommend),
    }

    joblib.dump(iforest, IFOREST_PATH)
    write_json(HYBRID_PATH, out)
    write_json(NOVELTY_CONFIG_PATH, {
        "status": "candidate - v1 remains the production detector",
        "iforest_file": IFOREST_PATH.name, "iforest_sha256": sha256(IFOREST_PATH),
        "reference_v1_sha256": v1_hash, "xgb_threshold": threshold,
        "novelty_threshold": t_official, "novelty_rule": "Suspicious if novelty_score > novelty_threshold",
        "novelty_score": "-IsolationForest.score_samples(x); higher = more unusual",
        "budget": OFFICIAL_BUDGET, "fitted_on": f"{len(normals)} normal rows of the train split",
        "fit_seconds": round(fit_s, 1),
        "statuses": {"0": "Normal Activity", "1": "Detected Attack",
                     "2": "Suspicious Unknown Activity - Requires Manual Review"},
        "developed_after_observing_v1_test_results": True,
    })

    for budget in BUDGETS:
        b = out["budgets"][str(budget)]
        print(f"budget {budget:.3f}: LOAO macro gain {b['loao']['macro_gain_hybrid_vs_xgb']:+.3f}  "
              f"LOFO macro gain {b['lofo']['macro_gain_hybrid_vs_xgb']:+.3f}")
    for r in official["lofo"]["per_group"]:
        print(f"  LOFO {r['held_out']:6s} xgb={r['xgb']['detection']['rate']:.3f} "
              f"iforest={r['iforest']['detection']['rate']:.3f} hybrid={r['hybrid']['detection']['rate']:.3f} "
              f"hybrid_fpr_B={r['hybrid']['fpr_half_b']['rate']:.4f}")
    print(f"Official: t_if={t_official:.4f} hybrid FPR half B={official_fpr_b['rate']:.4f}  "
          f"recommend_hybrid={recommend}")
    print(f"Wrote {HYBRID_PATH.relative_to(PROJECT_ROOT)}, {NOVELTY_CONFIG_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
