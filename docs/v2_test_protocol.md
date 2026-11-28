# v2 evaluation protocol (pre-registered)

Written on 2026-11-28, **before** any hybrid (XGBoost + Isolation Forest) result was computed and
**before** any v2 model was evaluated on KDDTest+ or KDDTest-21.

**Label for every v2 result: "developed after observing v1 test results".**
v1 (XGBoost @ 0.4) remains frozen and remains the reference. Nothing here may be used to tune v1.
v2 test results must not be used for any further optimization.

## 1. Models (all fixed before the run)

| Id | Model | Decision rule |
|---|---|---|
| `xgb` | frozen v1 `models/pipeline.joblib` (SHA-256 checked) | Attack if score >= 0.4 |
| `iforest` | `IsolationForest(n_estimators=200, max_samples=256, random_state=42)` on `log1p(numeric)` + one-hot categoricals, fitted on **normal rows of the train split only** | Anomaly if novelty score > t_if |
| `hybrid` | `xgb` OR `iforest` | Attack if xgb fires; otherwise "suspicious" if iforest fires |
| `multiclass` | `models/v2/pipeline_multiclass.joblib` (from `ml.train_v2`, unchanged) | argmax family, reported as identification only |

Novelty score = `-IsolationForest.score_samples(x)` (higher = more unusual).

## 2. Thresholds (selected without any attack row being evaluated)

- The normal rows of the validation split are divided 50/50 (seed 42) into half A and half B.
- `t_if` for `hybrid`: the smallest threshold such that FPR(`xgb` OR `iforest`) on half A <= budget.
- `t_if` for `iforest` alone: the smallest threshold such that FPR(`iforest`) on half A <= budget.
- FPR is **reported on half B**, which is never used to choose anything.
- **Official budget: 1%** (same as v1). 0.5% and 2% are sensitivity analysis only and are never deployed.
- In LOAO/LOFO, the threshold is recomputed for each fold from half A and that fold's XGBoost; the
  held-out attack rows are never used.

## 3. Decision rule inside KDDTrain+ (decided before the run)

Recommend integrating `hybrid` into the product only if, at the official 1% budget:

1. the macro-average detection gain (hybrid minus xgb, over held-out groups) is **>= 5 percentage points**
   in LOAO **or** in LOFO; and
2. hybrid FPR on half B is **<= 1.0%**.

Otherwise, report "the hybrid does not add enough detection for its false-alarm cost". Isolation Forest
can still feed an "Suspicious — needs review" status, but only if rule 2 holds.

## 4. Single KDDTest+ / KDDTest-21 evaluation

Run once with `python -m ml.evaluate_v2` after this file is committed. Report, for `xgb`,
`iforest` and `hybrid` at the official 1% budget:

- accuracy, precision, recall, F1, FPR and confusion matrix (hybrid: suspicious counted as Attack);
- detection recall per family with counts and exact 95% CIs;
- detection on the 17 attack types absent from KDDTrain+ (pooled and per type);
- three-state counts: Normal / Detected Attack / Suspicious Unknown Activity (and how many of the
  suspicious rows are really attacks, which is a precision for that status);
- `multiclass`: per-family precision/recall/F1 and the 5x5 confusion matrix, as family identification.

The results are reported as they are, including if the hybrid makes things worse. No threshold,
model or rule is changed after the run. If a bug forces a rerun, the first output is kept and the
reason is written here.
