# Status: App (Person 2, Full Stack)

| | |
|---|---|
| Date | 2026-11-28 |
| Branch | `feature/fullstack` (created from `origin/main`) |
| Base commit | `3178bf4` Add SentinelAI project skeleton (status first committed in `68300ad`) |
| Stage | Step 4: SOC dashboard done; real pipeline verified locally (outside the repo) |

## What exists (scaffold from `3178bf4`)

| File | Content | Open work |
|---|---|---|
| `backend/main.py` | FastAPI app, `GET /health` returns `model_loaded: false` (hardcoded) | TODO: `/predict`, `/metrics`, `/models`, `/history`, `/export/{id}`; real `model_loaded` |
| `backend/schemas.py` | Pydantic models for every contract response | Only `HealthResponse` used so far |
| `backend/prediction.py` | Artifact paths + `predict(df)` docstring | `raise NotImplementedError` |
| `backend/database.py` | `DB_PATH` + planned SQLite table in docstring | All functions TODO (bonus B5) |
| `frontend/app.py` | Streamlit landing page, calls `/health`, `API_URL` hardcoded | TODO: upload, table, totals, Plotly, alerts, history, export, replay |
| `tests/test_api.py` | 1 test: `GET /health` shape | TODO: `/predict` tests |

## Environment

- Python **3.11.9** (installed with `winget install -e --id Python.Python.3.11 --source winget`),
  virtualenv in `.venv/` (git-ignored), `pip install -r requirements.txt` OK, `pip check` clean.
- Installed versions (all match `requirements.txt`):

| Package | Version |
|---|---|
| fastapi | 0.115.6 |
| uvicorn | 0.32.1 |
| streamlit | 1.41.1 |
| plotly | 5.24.1 |
| pandas | 2.2.3 |
| scikit-learn | 1.5.2 |
| xgboost | 2.1.3 |
| joblib | 1.4.2 |
| pytest | 8.3.4 |

- Machine note: Avast Web/Mail Shield intercepts HTTPS, so pip failed with
  `CERTIFICATE_VERIFY_FAILED`. Fix used: export the "Avast Web/Mail Shield Root" certificate from
  the Windows store to a PEM file and run `pip install --cert <file> ...`. TLS checks stay on.

## Verification results (2026-11-28, Python 3.11.9)

| Check | Result |
|---|---|
| `python -m pytest -q` | `4 passed, 1 warning` (warning: starlette/anyio `DeprecationWarning`, harmless) |
| `uvicorn backend.main:app` + `curl /health` | HTTP 200 `{"status":"ok","version":"0.1.0","model_loaded":false}`; server stopped after |
| `frontend/app.py` parse (`ast.parse`) | OK |

## Step 2: CSV validation (`backend/csv_validation.py`)

`validate_csv(raw_bytes, schema) -> DataFrame`. All names and dtypes come from `schema.json`.
It returns the 41 features in schema order (int64 / float64 / str); `label` and `difficulty`
are dropped. Errors:

| Exception | HTTP | `detail` |
|---|---|---|
| `FileTooLargeError` | 413 | message (string) |
| `CSVValidationError` | 422 | list of problems (strings) |

Checks, in order (structural problems stop before value checks):

1. Size > `MAX_UPLOAD_MB` (env, default 10) -> 413.
2. Empty file; not UTF-8 (a UTF-8 BOM is accepted); NUL bytes.
3. Raw header read with `csv` **before** pandas: duplicate, missing and unexpected columns
   (only `label` / `difficulty` are tolerated).
4. Unreadable CSV (e.g. a row with too many fields); header only; > `MAX_ROWS` (env, default 50000) -> 422.
5. Per column: empty / `NaN` / `null` / `None` / `NA`; not a number; infinite;
   `int` = whole number >= 0 (`3.0` accepted); `*_rate` within [0, 1]; `category` non-empty
   (unknown categories accepted).

Error messages name the column and list at most 5 rows (`+N more`). Rows are 0-based data
rows, the same numbering as `row` in `/predict`.

Not done yet: the endpoint must read the upload with a bounded read (max + 1 bytes), so a huge
file is never fully loaded into memory. That belongs to `POST /predict`.

Fixtures: `tests/fixtures/schema.json` and `tests/fixtures/sample.csv` are copies of Person 1's
`models/schema.json` / `data/sample.csv` from `origin/feature/ai-ml` (`6c00ff4`). If Person 1
changes the schema, refresh them. `sample.csv` is added with `git add -f`, because `.gitignore`
(a shared file) ignores `*.csv`.

### Step 2 results (2026-11-28, Python 3.11.9)

| Check | Result |
|---|---|
| `python -m pytest -q` | `36 passed, 1 warning` (32 new in `tests/test_csv_validation.py`, same harmless warning) |
| 50,000-row CSV (6.5 MB, sample repeated) | validated in 2.25 s on this PC |

The tests caught one bug before commit: `inf` in an `int` column crashed the int cast instead
of returning a 422. It is fixed, and `test_infinite_values` now covers it.

## Step 3: `POST /predict` + model loader

**`backend/prediction.py`**
- Artifact folder: env `MODELS_DIR` (default `models/`; relative paths start at the project root).
- `init_model()` runs once at API startup (FastAPI lifespan). It loads `pipeline.joblib`,
  `config.json` and `schema.json`, then checks:
  - `threshold` is a number in [0, 1] and `selected_model` is set;
  - schema features are valid;
  - the pipeline has `predict_proba` and `classes_`, `classes_` is binary and contains `1` (Attack);
  - `feature_names_in_` (if present) equals the schema order.

  It logs the `pipeline.joblib` SHA-256. On any problem: no model, a `WARNING` with the reason
  in the uvicorn console, no crash.
- `predict(df)`: one `predict_proba` call per upload. The Attack column is found with
  `classes_.index(1)`, never assumed to be `[:, 1]`. `label = "Attack" if score >= threshold`
  on the raw (unrounded) score. `risk_score = round(score * 100)`. `attack_category` and
  `top_features` are `None`.
- Test injection: `set_model(build_model(fake, config, schema))`. The API never creates a fake by itself.

**`POST /predict`** (`backend/main.py`), checks in order:
1. 503 if no model: `{"detail": "Model not loaded: place pipeline.joblib, config.json and schema.json in models/ and restart the API."}`
2. Bounded read of `MAX_UPLOAD_MB` + 1 bytes; 413 if bigger.
3. `validate_csv` with the loaded schema; 422 `{"detail": [...]}`.
4. Predict; check `normal + attack == total == rows`; save the summary; 200 with the contract response.

The endpoint is a sync `def`, so FastAPI runs it in a thread and CPU-bound prediction does not
block the event loop.

**`backend/database.py`** (needed because `PredictResponse` requires `analysis_id`): SQLite at
env `DB_PATH` (default `sentinelai.db`, git-ignored by `*.db`). Table `analyses` stores only the
summary: `created_at` (UTC), `filename`, `model`, `threshold`, `total`, `normal`, `attack`.
Queries are parameterized. `list_analyses` / `get_analysis` are still TODO.

**`backend/schemas.py`**: `attack_probability` must be in [0, 1] and `risk_score` in [0, 100]
(Pydantic `Field`). No field added or renamed, so it still matches the contract.

### Step 3 results (2026-11-28, Python 3.11.9)

| Check | Result |
|---|---|
| `python -m pytest -q` | `57 passed, 1 warning` (21 in `tests/test_api.py`, same harmless warning) |
| Manual: `uvicorn` + `curl /health` | HTTP 200 `{"status":"ok","version":"0.1.0","model_loaded":false}` |
| Manual: `curl -F file=@tests/fixtures/sample.csv /predict` | HTTP 503 with the message above (no model in `models/`, as expected) |
| Startup log | `WARNING: Model NOT loaded (missing in ...\models: pipeline.joblib, config.json, schema.json). /predict will answer 503.` |

What `tests/test_api.py` covers with the FAKE predictor (fixed, known scores):
- 200 with the contract keys, and totals with `normal + attack == total`;
- row order;
- score `== threshold` gives Attack, the float just below gives Normal (both show `risk_score` 40);
- `classes_ = [1, 0]`;
- one `predict_proba` call per upload;
- `label` / `difficulty` ignored;
- 422 (missing column, empty file), 413, 503;
- the summary saved in SQLite;
- `/health` before and after loading;
- loader rejects a bad threshold, a missing `predict_proba`, `classes_` without `1`;
- startup with an empty `MODELS_DIR` does not crash;
- a real `joblib` bundle (a sklearn `DummyClassifier`, labeled FAKE) loads through the lifespan.

**Not tested yet: the real `pipeline.joblib`.** No real score has been produced by this API so far.

## Step 4: real model locally + SOC dashboard

### Real model (outside Git)

- `D:\sentinelai-models\` contains:
  - `config.json` and `schema.json`, exported with `git show origin/feature/ai-ml:models/<file>` (`6c00ff4`);
  - `pipeline.joblib`, already present. Its SHA-256
    `31e336d9976833bbf43be5d428ab5cdee9f8d49f2b695dfab250a44615b527bf` **matches** `docs/status-ml.md`.
- Start the API on it from PowerShell: `$env:MODELS_DIR = "D:\sentinelai-models"; python -m uvicorn backend.main:app`.
  - The startup log shows `Model loaded: xgboost, threshold 0.4, pipeline.joblib SHA-256 31e336d9...`.
  - `/health` returns `model_loaded: true`.
- Smoke test on `tests/fixtures/sample.csv`:
  - `classes_ = [0, 1]`; 10 Attack, 10 Normal;
  - all 20 labels agree with Person 1's `data/sample_labels.csv` (10 normal, 10 attacks).
  - These are 20 validation rows: this is a wiring check, not an evaluation.
  - Person 1 did not publish expected scores, so the scores themselves were not parity-checked.

### Dashboard (`frontend/`)

| File | Role |
|---|---|
| `app.py` | Entry point: `st.navigation` (Scan, AI Performance, About) + status header |
| `theme.py` | Palette, system font stacks (offline), shared Plotly template `sentinel` |
| `styles.py` | Injected CSS (hides Streamlit chrome, glass cards, Attack glow, focus, reduced motion) + HTML components |
| `charts.py` | Threat gauge, Normal/Attack donut, Attack score histogram with threshold line, attack surface bars |
| `api.py` | Only link to the backend: `API_URL` env (default `http://127.0.0.1:8000`), timeouts 3 s (`/health`) and 5 s connect / 180 s read (`/predict`) |
| `utils.py` | Pure helpers: KPIs, results table, filter/sort, attack surface, feature groups, error rows from 1, CSV export with formula-injection guard |
| `views/scan.py`, `views/performance.py`, `views/about.py` | Pages |
| `.streamlit/config.toml` | Dark theme matching `theme.py`, minimal toolbar, no usage stats |

- **Header pills** show only facts: API online/offline and model loaded (from `/health`), plus
  model name and threshold from the last `/predict` response.
- **Scan page** results are kept in `st.session_state`, so filters and page changes never resend
  the file. The page shows: threat gauge (share of rows classified Attack, labeled as not a
  severity), 4 KPI cards, donut, score histogram, attack surface, filterable table (rows from 1,
  "Attack score" as a progress bar), connection inspector (41 raw features in 4 groups, no
  invented explanation) and CSV export.
- **AI Performance** shows "Not yet evaluated" until `GET /metrics` exists (step 5).
- `frontend/pages/.gitkeep` was removed: an empty `pages/` folder conflicts with `st.navigation`.

### Step 4 results (2026-11-28)

| Check | Result |
|---|---|
| `python -m pytest -q` | `83 passed, 1 warning` (26 new in `tests/test_frontend.py`) |
| Streamlit `AppTest` with the API running on the real model | 0 exceptions in 14 scenarios: empty state; results; Attack and Normal filters; results without features; the 6 error kinds; AI Performance; About; API stopped (pill "API offline") |
| `streamlit run frontend/app.py --server.headless true` | `/_stcore/health` = `ok`, `GET /` = HTTP 200, then stopped |
| Headless Edge screenshots (DevTools protocol) | Empty state, full results (real scan of `sample.csv`), 503 card and About page all rendered as designed |

**Environment bug found: `pyarrow` is not pinned.** pip installed `pyarrow 26.0.1`, which
requires NumPy >= 2, but `requirements.txt` pins `numpy==1.26.4`. As a result `st.dataframe`
crashed (`ImportError: pyarrow requires NumPy 2.0 or newer`). Fixed **only in the local
`.venv`** with `pyarrow==18.1.0` (`pip check` is clean). Proposal for the shared
`requirements.txt`, to agree with Person 1: add `pyarrow==18.1.0` under Frontend. A fresh
install will hit the same crash until this is done.

**Not verified in a real browser by a person:**
- clicking the upload widget and the Analyze button (the screenshots preload one real API scan instead);
- the downloads (sample, export);
- sidebar clicks and hover effects;
- small screens.

Known Streamlit 1.41 behavior: opening a sub-page URL directly (e.g. `/about`) shows a
"Page not found" dialog, while the page itself renders behind it.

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
2. The contract does not define the body of a 422 ("list of problems") or a 503 error. See the
   proposal below.
3. `GET /metrics` returns raw `metrics.json`, so there is no Pydantic model. Fine, because Person 1
   adds extra keys (`threshold`, `family_recall`, `kddtest_21`, `sample_count`).

## Error format: proposal (to confirm with Person 1)

Keep FastAPI's default error body `{"detail": ...}`:

- **422** (invalid CSV): `detail` is a **list of problems**, one human-readable message per
  problem (missing column, wrong type, empty file, ...).
- **503** (model not loaded): `detail` is a single message saying what is missing and how to fix it.

`docs/integration-contract.md` is **not** changed yet. Once Person 1 agrees, update the contract
in its own commit.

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

1. Agree with Person 1 on pinning `pyarrow==18.1.0` in `requirements.txt`.
2. Step 5: `GET /metrics` and the AI Performance page (validation vs KDDTest+ shown separately).
3. Ask Person 1 for expected scores on `data/sample.csv` to do a real score parity check.
