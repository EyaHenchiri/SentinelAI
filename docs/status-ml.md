# ML Status (Person 1)

Owner: Person 1 (AI/ML). Branch: `feature/ai-ml` (from `main` @ `3178bf4`).
Last update: 2026-11-28.

## Summary

| Stage | State |
|---|---|
| A. Dataset, schema, sample | Done |
| B. Preprocessing + training (LR, RF, XGBoost) + validation threshold | Done |
| C. Final evaluation on KDDTest+ | **Done** (2026-11-28). Model **frozen**: xgboost @ 0.4 |
| D. Bonus (multiclass, SHAP) | Not started |

## Environment

- Python 3.11.9, venv `.venv`, packages exactly as pinned in `requirements.txt`
  (scikit-learn 1.5.2, xgboost 2.1.3, pandas 2.2.3, numpy 1.26.4, joblib 1.4.2, shap 0.46.0).

## Dataset

Source: GitHub mirror `jmnwong/NSL-KDD-Dataset` (`master`), because the official UNB page
(https://www.unb.ca/cic/datasets/nsl.html) requires a registration form. Row counts match the
official sizes. Verify these checksums if you download it again:

| File | Rows | SHA-256 |
|---|---:|---|
| KDDTrain+.txt | 125973 | `1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95` |
| KDDTest+.txt | 22544 | `fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84` |
| KDDTest-21.txt | 11850 | `746993ac9e25868827cacf09eab450050a2a1056e1ce48a1ad39f5dc801d531d` |

KDDTrain+ facts (from `python -m ml.prepare_data`, full details in `data/processed/eda_summary.json`):
- 43 columns, 0 missing values, 0 duplicate rows, 16 duplicate feature rows (same features).
- Families: normal 67343, DoS 45927, Probe 11656, R2L 995, U2R 52.
- `*_rate` columns are floats in [0, 1]; the other numeric columns are non-negative ints.
  `su_attempted` takes the values {0, 1, 2}, so it is not strictly binary.
- `num_outbound_cmds` is constant (always 0). It is kept so the 41-feature contract holds.
- Categorical cardinality: protocol_type 3, service 70, flag 11.
- KDDTest+ contains 17 attack names that never appear in training (e.g. apache2, mscan, snmpguess).
  All of them are mapped in `ml/preprocessing.py::ATTACK_FAMILY`; an unknown label raises an error.

## Protocol (frozen before any test result)

- Split: 80/20 `train_test_split`, stratified by family (normal/DoS/Probe/R2L/U2R), `random_state=42`.
  train = 100778 rows, validation = 25195 (R2L 199, U2R 10 in validation).
- Pipelines: `ColumnTransformer` (OneHotEncoder `handle_unknown="ignore"` on 3 categoricals; StandardScaler
  for LR, passthrough for tree models) + model. Fitted on the train split only.
- Threshold: grid 0.05..0.95 (step 0.05). Per model, pick the max validation F1 with validation FPR <= 1%.
- Selection: highest validation F1 at the chosen threshold. The selected pipeline is saved as fitted on
  the train split (no refit), so the threshold stays valid.

## Validation results (real, `python -m ml.train`)

| Model | Threshold | Accuracy | Precision | Recall | F1 | FPR | Fit time |
|---|---:|---:|---:|---:|---:|---:|---:|
| logistic_regression | 0.75 | 0.9701 | 0.9901 | 0.9452 | 0.9671 | 0.0082 | 3.2 s |
| random_forest | 0.50 | 0.9991 | 0.9992 | 0.9988 | 0.9990 | 0.0007 | 9.1 s |
| **xgboost (selected)** | 0.40 | 0.9992 | 0.9991 | 0.9993 | 0.9992 | 0.0008 | 5.6 s |

Detection recall by family on validation (support in brackets):

| Model | DoS (9186) | Probe (2331) | R2L (199) | U2R (10) |
|---|---:|---:|---:|---:|
| logistic_regression | 0.974 | 0.910 | **0.070** | 0.400 |
| random_forest | 1.000 | 0.997 | 0.975 | 0.900 |
| xgboost | 1.000 | 0.998 | 0.990 | 0.900 |

Notes:
- RF and XGBoost are almost tied (F1 difference 0.0002). That gap is within noise, so the "winner" is not
  a strong claim.
- Validation comes from the same distribution as training, so it is optimistic. KDDTest+ contains
  new attack types and is expected to be harder. We will report it honestly, whatever it shows.
- U2R has only 10 validation rows, so its recall is very uncertain.
- Reproducibility: training was run twice and gave identical validation metrics.

## Final test results (real, `python -m ml.evaluate`, run once on 2026-11-28)

The freeze was approved by Person 1 before the run. Before evaluating, the pipeline SHA-256 on disk was
checked against `manifest.json` (they matched). Nothing was changed after seeing these numbers.

Selected model on KDDTest+ (22544 rows): **xgboost @ threshold 0.4**

| Accuracy | Precision | Recall | F1 | FPR |
|---:|---:|---:|---:|---:|
| 0.7991 | 0.9691 | 0.6683 | 0.7911 | 0.0281 |

Confusion matrix (KDDTest+):

| | Predicted Normal | Predicted Attack |
|---|---:|---:|
| **Actual Normal** | TN 9438 | FP 273 |
| **Actual Attack** | FN 4257 | TP 8576 |

Detection recall by family on KDDTest+ (support in brackets): DoS 0.873 (7458), Probe 0.774 (2421),
**R2L 0.064 (2754)**, **U2R 0.075 (200)**.

All candidates on the test set, each at its own validation-chosen threshold (reporting only; the selection
was made on validation):

| Model | Validation F1 | Test accuracy | Test precision | Test recall | Test F1 | Test FPR |
|---|---:|---:|---:|---:|---:|---:|
| logistic_regression | 0.9671 | 0.7402 | 0.9182 | 0.5967 | 0.7234 | 0.0702 |
| random_forest | 0.9990 | 0.7667 | 0.9681 | 0.6102 | 0.7486 | 0.0266 |
| **xgboost** | 0.9992 | 0.7991 | 0.9691 | 0.6683 | 0.7911 | 0.0281 |

KDDTest-21 (11850 rows, harder subset, extra stress test): accuracy 0.6179, recall 0.5610, F1 0.7062,
FPR 0.1259.

Interpretation (honest limits):
- There is a big gap between validation (F1 0.999) and test (F1 0.791). KDDTest+ contains 17 attack types that
  never appear in training, and it has a different family mix (R2L is 2754 of 22544 test rows vs 995 of
  125973 in training).
- High precision (0.969), low recall: when the model says Attack it is usually right, but it misses a third
  of the attacks. Almost all missed attacks are R2L/U2R.
- The ranking of the 3 models is the same on validation and test (xgboost > RF > LR), which supports the
  selection.

## Artifacts (in `models/`)

| File | In Git | Notes |
|---|---|---|
| `pipeline.joblib` | No | XGBoost pipeline, 640944 bytes, SHA-256 `31e336d9976833bbf43be5d428ab5cdee9f8d49f2b695dfab250a44615b527bf` |
| `pipeline_<model>.joblib` | No | all 3 candidates (for the comparison) |
| `config.json` | Yes | `selected_model=xgboost`, `threshold=0.4` |
| `schema.json` | Yes | 41 features, dtype int/float/category, categorical values seen in train |
| `validation_metrics.json` | Yes | full validation results + threshold sweeps |
| `manifest.json` | Yes | checksums, versions, split, criterion, command |
| `metrics.json` | Yes | final KDDTest+ metrics + KDDTest-21 + validation/test comparison |

`data/sample.csv`: 20 unlabeled rows from the validation split (10 normal, 4 DoS, 3 Probe, 2 R2L, 1 U2R).
Ground truth is in `data/sample_labels.csv` (row is 0-based).

## Reproduce

```bash
python -m ml.prepare_data   # schema, sample, EDA (KDDTrain+ only)
python -m ml.train          # ~20 s on CPU
python -m ml.evaluate       # KDDTest+ (only after the freeze)
python -m pytest -q         # 31 passed
```

## Tests

`python -m pytest -q`: 31 passed (2026-11-27).

## Contract notes and open points for Person 2 (to agree on, nothing changed silently)

1. Followed the **committed** `docs/integration-contract.md`. `PERSON_1_AI_ML.md` proposes a different v1
   (`row_id` 1-based, `attack_score`, `schema_version`, rejecting extra columns). These have not been adopted.
   Both humans need to choose one.
2. `attack_probability` is the raw `predict_proba` score. It is **not calibrated**. The UI should not
   call it a "probability of attack" or a severity.
3. Additive files/fields not in the contract: `validation_metrics.json`, `manifest.json`,
   `pipeline_<model>.joblib`; `values` listed for all 3 categoricals in `schema.json`; extra keys in
   `metrics.json` (`threshold`, `family_recall`, `kddtest_21`, `sample_count`, test rows in `comparison`).
   The contract's existing keys are unchanged.
4. `.gitignore`: added an exception for `data/sample.csv` and `data/sample_labels.csv` (otherwise blocked by `*.csv`).
5. `ml.preprocessing.validate_features(df)` validates/reorders the 41 columns. Person 2 can reuse it in
   `backend/prediction.py` if useful.
6. The remote already has branches `ai-ml` and `fullstack`, but CLAUDE.md says `feature/ai-ml` /
   `feature/fullstack`. I used `feature/ai-ml`. The team should pick one.
7. `docs/PERSON_2_FULLSTACK.md` (appeared locally, untracked) conflicts with the committed contract on:
   1-based rows (contract: `"row": 0`) and rejecting `label`/`difficulty` columns (contract: allowed and ignored).
   `validate_features` follows the contract (drops extras). This needs a joint decision.
8. `validate_features` enforces what Person 2's playbook asks for: int columns non-negative integers,
   `*_rate` in [0, 1], finite, non-empty categories; unknown categories allowed.

## Next action

1. Push `feature/ai-ml`; open a PR to `main` with human approval.
2. Person 2: integrate `pipeline.joblib` (shared outside Git, check its SHA-256), use `data/sample.csv` for a parity check.
3. Bonus: SHAP explanations for selected rows (explains why R2L is missed), then multiclass.
   The binary model stays frozen; a bonus never replaces it.
