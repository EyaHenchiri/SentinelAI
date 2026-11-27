# Status: App (Person 2, Full Stack)

| | |
|---|---|
| Date | 2026-11-28 |
| Branch | `feature/fullstack` (created from `origin/main`) |
| Base commit | `3178bf4` Add SentinelAI project skeleton |
| Stage | Step 1: inventory only, no app code changed |

## What exists (scaffold from `3178bf4`)

| File | Content | Open work |
|---|---|---|
| `backend/main.py` | FastAPI app, `GET /health` returns `model_loaded: false` (hardcoded) | TODO: `/predict`, `/metrics`, `/models`, `/history`, `/export/{id}`; real `model_loaded` |
| `backend/schemas.py` | Pydantic models for every contract response | Only `HealthResponse` used so far |
| `backend/prediction.py` | Artifact paths + `predict(df)` docstring | `raise NotImplementedError` |
| `backend/database.py` | `DB_PATH` + planned SQLite table in docstring | All functions TODO (bonus B5) |
| `frontend/app.py` | Streamlit landing page, calls `/health`, `API_URL` hardcoded | TODO: upload, table, totals, Plotly, alerts, history, export, replay |
| `tests/test_api.py` | 1 test: `GET /health` shape | TODO: `/predict` tests |

## Verification results

**Not run.** There is no working Python interpreter on this PC: the `py` launcher still lists
`C:\Program Files\Python312\python.exe`, but that file no longer exists, and `python` resolves to
the Microsoft Store stub. So `.venv` was not created, `requirements.txt` was not installed, and
`pytest`, `uvicorn` + `GET /health` and the `frontend/app.py` parse check have not been run.
Next action: install Python 3.11 (the project target), then rerun these checks and update this file.

## Contract decisions (agreed with Person 1)

- `docs/integration-contract.md` is the only reference. The "proposed v1" sections in
  `docs/PERSON_1_AI_ML.md` / `docs/PERSON_2_FULLSTACK.md` are **not** adopted.
- Therefore: `row` starts at 0; the field is `attack_probability`; `label` / `difficulty` columns
  are accepted and ignored; `GET /health` returns `model_loaded`.
- The score is not calibrated. The UI labels it **"Attack score"**, never "probability".
- Branches: Person 1 = `feature/ai-ml`, Person 2 = `feature/fullstack`. The older remote branches
  `ai-ml` and `fullstack` have no extra commits compared with `main`.

## `backend/schemas.py` vs contract

All fields match the contract (`HealthResponse`, `PredictionItem`, `PredictionSummary`,
`PredictResponse`, `ModelInfo`, `HistoryItem`). Gaps to handle later, not fixed here:

1. No range checks: `attack_probability` (0..1) and `risk_score` (0..100) are plain `float` / `int`.
2. The contract does not define the body of a 422 ("list of problems") or a 503 error. We need to
   agree on a shape (proposal: FastAPI `{"detail": [...]}`).
3. `GET /metrics` returns raw `metrics.json`, so there is no Pydantic model. Fine, because Person 1
   adds extra keys (`threshold`, `family_recall`, `kddtest_21`, `sample_count`).

## Dependencies on Person 1

Seen on `origin/feature/ai-ml` (`6c00ff4`), not yet merged into `main`:

| Artifact | Channel | Status |
|---|---|---|
| `models/schema.json` | Git | Published: 41 features, `dtype` int/float/category |
| `data/sample.csv` | Git | Published: 20 rows, 41 columns (labels in `data/sample_labels.csv`) |
| `models/config.json` | Git | Published: `xgboost`, `threshold` 0.4 |
| `models/metrics.json` | Git | Published |
| `models/pipeline.joblib` | Outside Git | Expected SHA-256 `31e336d9976833bbf43be5d428ab5cdee9f8d49f2b695dfab250a44615b527bf` (per `docs/status-ml.md`); to check on receipt |

Person 1 built the pipeline with scikit-learn 1.5.2, xgboost 2.1.3 and joblib 1.4.2, the same versions as `requirements.txt`.

## Next step

CSV validation + `POST /predict`, tested with an injected fake predictor. The fake is used **only
in tests**, never as a runtime fallback: if the model is missing, the API returns 503.
