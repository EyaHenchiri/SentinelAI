# Status: App (Person 2, Full Stack)

| | |
|---|---|
| Date | 2026-11-28 |
| Branch | `feature/fullstack` (created from `origin/main`) |
| Base commit | `3178bf4` Add SentinelAI project skeleton (status first committed in `68300ad`) |
| Stage | Hybrid integration verified (Steps 0-3); Step 6 English/French interface done; pull request next |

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

## Step 5A: `GET /metrics`, AI Performance page, premium redesign

### Real `metrics.json` vs contract (section 1)

Read with `git show origin/feature/ai-ml:models/metrics.json` (commit `6c00ff4`), copied to
`D:\sentinelai-models\metrics.json` (outside Git, SHA-256 `45841f98c9995d1fee461bc269a5f171c965b90ee8134802d8be0739b73279a7`). Every key of the
contract is present with real values (no null). Differences, all **additive**:

| Real file | Contract | How the app reads it |
|---|---|---|
| `binary.family_recall` = `{family: {recall, support}}` | absent | Bars on the AI Performance page (also accepts a top-level `family_recall`) |
| `comparison[]` has `split: "test"` rows too, plus `threshold`, `accuracy`, `precision` | validation rows only | The selection table keeps `split == "validation"` only |
| `threshold`, `binary.threshold`, `binary.sample_count` | absent | Shown in the test section and the model card |
| `kddtest_21` (harder subset) | absent | Not shown yet |
| `note`, `evaluated_at`, `test_file_sha256`, `pipeline_sha256` | absent | `note` and date in Methodology; `pipeline_sha256` in the model card |

The contract is **not** changed. Person 1 already lists these extra fields in `docs/status-ml.md`.

### `GET /metrics` (`backend/main.py`)

- Returns `MODELS_DIR/metrics.json` unchanged, read on every call (a new evaluation shows without restart).
- `503 {"detail": ...}` if the file is missing, unreadable, not valid JSON (NaN/Infinity rejected,
  they are not valid JSON) or not a JSON object.
- Tests (`tests/test_api.py`, FAKE metrics in a temp folder): contents returned as is with nulls kept,
  missing file, 4 kinds of broken file, file re-read after a change.

### AI Performance page (`frontend/views/performance.py`)

- 01 Model selection: validation rows only, F1 / recall / FPR, selected model highlighted
  (green edge + "Selected" text), badge "Validation".
- 02 Final evaluation: 5 KPI (accuracy, precision, recall, F1, FPR), confusion matrix heatmap
  (rows = actual class, columns = predicted class, TN/FP/FN/TP written in the cells), recall by
  attack family with test support, badge "Independent test".
- 03 Reading the numbers: FP/FN in plain words with the real counts, why recall and FPR both matter,
  methodology (80/20 stratified split, seed 42, threshold = max F1 with FPR <= 1 %, KDDTest+ used
  once after the freeze, unseen attack types). Methodology text matches `docs/status-ml.md`.
- A null value is shown as "Not computed yet" (`utils.fmt_pct`), never as a number.
- Warning if the last scan used another model/threshold than the one in `metrics.json`.

### Redesign (all pages)

- Fonts: Inter + JetBrains Mono, variable WOFF2 (Latin subset, SIL OFL, licenses next to them) in
  `frontend/static/fonts/`, served by Streamlit static serving (`enableStaticServing`). Streamlit 1.41
  serves `.woff2` as `text/plain`; Edge still loads them (checked with `document.fonts.check`).
  System fonts remain the fallback.
- Hero header (shield with halo, CSS radar sweep), background grid + cyan / dark violet glows,
  frosted cards with a 1px gradient edge, per-card accent, 2px hover lift.
- Bento overview: thick 240-degree gauge (emerald -> amber -> coral) + 4 KPI, count-up on first
  display (`st.components.v1.html` iframe; final values are in the HTML, so they are right without JS).
  Gauge bands (5 % / 25 %) are a display cue, written on the card.
- Numbered sections (01 Overview ... 05 Inspector) with a staggered fade + 8px rise, once per mount.
  All motion off under `prefers-reduced-motion`.
- Sidebar: logo, navigation icons, System status (API, model, threshold of the last scan) and
  Model card (from `GET /metrics`: model, threshold, evaluated pipeline SHA-256, evaluation date).
- Inspector: big Attack/Normal badge, score bar with the threshold mark, features in 4 cards.
  Values far from the Normal rows of the same file are amber with a marker and the Normal median
  ("Compared with Normal rows in this file — not a model explanation"). Rule in
  `utils.unusual_features`: outside median +/- 3 x 1.4826 x MAD, or != median when the Normal rows
  all share one value, or a category no Normal row has; needs >= 5 other Normal rows.
- `server.maxUploadSize = 10`, so the upload box shows the API limit (10 MB).

### Step 5A results (2026-11-28)

| Check | Result |
|---|---|
| `python -m pytest -q` | **107 passed** (24 new: 7 API `/metrics`, 17 frontend helpers) |
| `GET /metrics`, real API + real files | 200, same content as the file; 503 with an empty models folder |
| AppTest (real API, real model) | 0 exceptions: empty, results, 2 filters, no features, 6 errors, Performance (badges, selected row, real FP count 273, 2 charts), About, Performance with API offline |
| Count-up final values (read in the iframe) | Scan 50.0 / 20 / 10 / 10 / 50.0; Performance 79.9 / 96.9 / 66.8 / 79.1 / 2.81 (= `metrics.json`) |
| Edge headless screenshots, 4 rounds | Fixed: header pills wrapping, overview below the fold, gauge ticks over the value, chart card edge hidden under Plotly, overlapping confusion-matrix text, Streamlit table borders, feature names broken mid-word, uneven attack-surface cards, misaligned KPI strip, buttons broken at 1024 px |

**Not checked by a person in a browser:** clicking Upload / Analyze / downloads (screenshots use a
preview script that runs a real scan), hover lift, radar and count-up motion as seen by a person
(screenshots are still frames), reduced-motion mode visually, phones and widths under 1024 px.
Known Streamlit 1.41 behavior: opening `/performance` or `/about` directly by URL shows a
"Page not found" box; navigating with the sidebar does not.

**Proposal for Person 1 (contract change, not done):** add `trained_at` and the loaded pipeline
`sha256` to `GET /health`, so the model card shows the training date and the model actually loaded
(today it shows the evaluated pipeline from `metrics.json`).

## Step 5B: design review, light/dark theme, history, export

### Design review (design-taste-frontend app-screens, impeccable, ui-ux-pro-max, frontend-design, emil-design-eng, interaction-design)

Audit of the 5A dashboard (Edge screenshots of Scan, AI Performance, About + the skill's `lint.mjs --app` on the
extracted CSS): **17 FAIL, 33 WARN**. Template tells found: background gradients and glows, glass cards
(backdrop blur), gradient card edges and soft shadows, a hero header with a decorative radar, numbered tracked
uppercase eyebrows (01 OVERVIEW), icons in tinted squares on every KPI, count-up and staggered entrance
animations, a gradient gauge with a halo, a donut that repeated the KPIs, emoji in the table, navy-tinted dark,
Tailwind default colours, Inter as the kit face.

Direction dealt by `draw.mjs --app --kind markets` (seed 1426119788): **data-terminal**, a monitoring screen read
in long sessions. Kept whole: true neutral greys, panels one tone step from the ground with a 1px edge, colour
only on data and status, every selection is the same 1px accent line under its label, every figure in a
monospace with tabular digits, sentence case, no entrance motion (motion = feedback only: button press scale
0.97 in 160 ms, hover colour 120 ms). Face: Public Sans (text) + JetBrains Mono (figures), local files.
Signature element: the **connection tape** (every row of the uploaded file in order, bar height = Attack score,
threshold line), next to the score histogram. Each screen answers one question in its title row
(Scan: "10 of 20 connections in sample.csv scored at or above the 0.4 threshold (50.0 %)").

After: `lint.mjs --app` **0 FAIL**, 32 WARN, all defended: `mono` = the style's "every figure in mono"
decision; `shadow` = the 1px selection lines drawn with `inset box-shadow` (not shadows).

Rounds (capture -> critique -> fix), all with Edge headless screenshots:
1. KPI strips stacked (Streamlit strips CSS custom properties from inline styles -> classes `n2`..`n6`);
   sidebar/summary text at 17px (Streamlit's own size won -> scoped rule); disabled Analyze unreadable in dark;
   trend ticks 13/38 and line on the top edge; ragged matrix/family row.
2. History summary overflowed its panel (Streamlit sizes children without the padding -> HTML panel);
   stretched "Two kinds of mistakes" card with a blank band (`align-items: start`); threshold label over the
   tape's bars; histogram top tick equal to the maximum and a duplicate legend; trend ticks without unit.
3. Threshold value clipped at the tape's right edge; KPI strip touching the panels below; "0 %" over "#1";
   Export buttons overlapping at 1024px; crowded histogram ticks.
4. Check round (1440 dark/light, 1024): no new defect. PDF: disclaimer alone on page 2 -> layout tightened,
   20 rows + disclaimer on one A4 page (tested).

### Light / dark theme

- Sidebar control Dark / Light, kept in `st.session_state["theme_mode"]`. Two full palettes in `theme.py`;
  every text colour reaches 4.5:1 on ground, surface and raised in both modes (tested). CSS variables built
  per mode, two Plotly templates (`sentinel-dark`, `sentinel-light`).
- Streamlit's own widgets (table, select, uploader, buttons) follow too: the app sets Streamlit's theme config
  and reruns once when the mode changes. **Limit:** that config is per server process, so two people on one
  server with different modes would swap each other's widget colours. Fine for a one-person demo.

### `GET /history` and the predictions table

- `database.py`: new table `predictions(analysis_id, row, label, attack_probability, risk_score)` filled by
  `/predict` in the same transaction as the summary (`executemany`, parameterized). New column
  `analyses.model_sha256` (the loaded pipeline's SHA-256), added automatically to an older database
  (checked on a real 5A database).
- `GET /history`: contract `HistoryItem` list (id, created_at, filename, total, attack), newest first.
- History page: trend of the Attack share per scan, all scans in a table (click a row = its summary and exports).

### `GET /export/{id}?format=csv|pdf`

- CSV (default): `row` (from 1), `label`, `attack_score`, `risk_score`; text cells starting with = + - @ tab CR
  are prefixed with `'` (formula injection). PDF (fpdf2, light, A4): SentinelAI header, date, file, model,
  threshold, SHA-256 short, 4 KPIs, a Normal/Attack 100 % bar with counts, top 20 rows by score, then
  "Attack score is a model score, not a calibrated probability. NSL-KDD historical data, not live traffic."
  `404` if the id does not exist, `422` for another format. Matches contract section 4.
- Buttons Export CSV / Export PDF on the Scan page after a scan and in History.

### AI performance

- New section "Stress test on KDDTest-21" (pill "Stress test") with its 5 KPIs, from `metrics.json`
  `kddtest_21`. Order changed to answer the screen's question first: final test, stress test, validation.

### Step 5B results (2026-11-28)

| Check | Result |
|---|---|
| `python -m pytest -q` | **123 passed** (API: history, export CSV/PDF, 404, 422, CSV content and formula guard, rows stored, DB upgrade; frontend: AA contrast both modes, tape, history, stress, findings) |
| Real API + real model | `/history` 200, `/export` CSV and PDF 200, unknown id 404; PDF opened in Edge and read |
| AppTest (real API, real model) | 0 exceptions on 17 scenarios: empty, results (dark and light), 6 errors, Performance, History, About, API offline |
| Design lint (`lint.mjs --app`) | 17 FAIL before, 0 FAIL after |

**Not checked by a person in a browser:** clicking Upload, Analyze and the download buttons (screenshots use a
preview script that runs a real scan; exports were fetched from the API directly), clicking a History row,
switching the theme by hand (switched by script in Edge), hover and press feedback, keyboard use, phones
(only 1440 and 1024 were captured). `/performance` opened directly by URL still shows Streamlit 1.41's
"Page not found" box; the sidebar navigation does not.

**Shared file, not committed:** `requirements.txt` gets `fpdf2==2.8.3` (new, needed by the PDF export) and
`pyarrow==18.1.0`. Installed in the local `.venv` only until Person 1 agrees.

## Hybrid detector integration (Person 1's v2), Steps 0 and 1

### Step 0: merge and checks (2026-11-28)

- `origin/feature/ai-ml` (`c58b09f`, ML code freeze) merged into `feature/fullstack` (`9bb0d0b`). No conflicts:
  no file was changed on both sides; nothing under `backend/` or `frontend/` came from the merge.
- `requirements.txt`: the merge does not add `fpdf2==2.8.3` nor `pyarrow==18.1.0`; both stay a local,
  uncommitted change until Person 1 agrees. The ML code needs no new package.
- Model files, all git-ignored, all checked against their manifests:

| File | Expected SHA-256 (manifest) | Result |
|---|---|---|
| `models/pipeline.joblib` | `31e336d9…527bf` (`models/manifest.json`) | match |
| `models/v2/novelty_iforest.joblib` | `dc0307d9…f64ed` (`models/v2/novelty_config.json`) | match |
| `models/v2/pipeline_multiclass.joblib` | `03a201c7…5871a` (`models/v2/manifest.json`) | match |

  `pipeline_binary_weighted.joblib` (`a38e2894…`) was also received; the detector does not use it.
- `HybridDetector` reads `models/` and `models/v2/` (path fixed in `ml/preprocessing.py`), not `MODELS_DIR`.
  Decision: the API now starts **without** `MODELS_DIR`, so both read `models/`. `D:\sentinelai-models`
  is a backup copy (its JSON files have the same content as `models/`, only line endings differ).
- Tests after the merge, with all three model files: **187 passed, 0 skipped**.

### Step 1: backend (`1e0fb4d`)

- Startup: v1 bundle (its SHA-256 checked against `models/manifest.json` before unpickling), then the v2
  files are checked by the API itself, then `HybridDetector(novelty=SENTINEL_NOVELTY)`.
  - a v2 file **absent** -> `v1_fallback`: the v1 model answers alone, same `label` and score;
  - a v2 (or v1) file with a **wrong hash** -> nothing is loaded, `/predict` answers 503;
  - `MODELS_DIR` pointing outside `models/` -> `v1_fallback` and a warning in the logs.
- `/predict` uses `detector.analyze(df, explain=True, max_explained=200)`; every `label` is re-checked
  against the v1 threshold rule. A `v1_fallback` answer keeps exactly the contract keys
  (`response_model_exclude_unset`).
- `/health`: optional `model_mode` (`hybrid` / `v1_only` / `v1_fallback`) and `model_error`.
- `schemas.py` + `integration-contract.md` updated together (Person 1 informed): optional `status`,
  `status_label`, `anomaly_score`, `anomaly_threshold`, `detection_source`, `recommended_action`,
  `novelty_enabled`; `top_features[*]` gets `direction`, `feature_value` (number or text), `reason`.
- Results with the real models on `data/demo_replay.csv` (18 rows): `hybrid` 6 attacks, 4 suspicious,
  8 normal, 0.27 s; `v1_only` 6 attacks, 0 suspicious, 12 normal, 0.24 s.
- Tests: **197 passed** (10 new: detector fields kept, v1 keys unchanged, a lying detector refused,
  fallback in both modes, wrong v2 hash -> 503, wrong v1 hash never unpickled, MODELS_DIR guard,
  invalid `SENTINEL_NOVELTY`).

Start the API (PowerShell, project root):
```powershell
.\.venv\Scripts\Activate.ps1; Remove-Item Env:MODELS_DIR -ErrorAction SilentlyContinue; $env:SENTINEL_NOVELTY = "1"; python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Use `$env:SENTINEL_NOVELTY = "0"` for v1 only, then restart.

UI wording agreed: "Detection score" (not "Attack score", never "probability") and
"Suspicious unknown activity – needs review" (shown as to-be-checked, not as an attack).

### Step 2: dashboard for the hybrid detector

- **Three statuses**, each with a colour, a word and an icon: Attack (red, triangle), Suspicious unknown
  activity – needs review (amber, eye; shown as to-be-checked, never as an attack), Normal (green, check).
  Amber now means only "Suspicious"; the inspector's "unusual value" marks moved to the accent colour.
- Scan page: KPI strip Attack / Suspicious / Normal / Connections / Attack share (the three statuses add up
  to the total); connection tape and score histogram coloured by status; table with a Status column
  (glyph + word + colour), a Family column and the filter All / Attack / Suspicious / Normal; an
  "Attack family" bar list among the Attack rows next to the protocol/service/flag lists.
- Connection inspector: for an Attack or Suspicious row, detection source, predicted family (or "—"),
  recommended action, and the SHAP top 5 as signed horizontal bars (right = towards Attack, left =
  towards Normal) with the feature, its value and the "reason" text, plus "SHAP shows the model's
  contributions, not proof of cause."
- "Detection score" everywhere in the UI, PDF and CSV (JSON keys unchanged).
- Mode from `/health` beside the page title and in the sidebar (Hybrid / v1 only / v1 fallback / not
  loaded) with `model_error` as the reason; a notice on the Scan page in v1 fallback.
- Without the novelty detector the interface does not claim "0 suspicious": `v1 only` shows "—"
  ("novelty detector off"), `v1 fallback` shows "—" ("needs the hybrid detector") and hides the
  Suspicious filter, families and SHAP.
- Exports: `predictions` stores `status`, `attack_category`, `recommended_action`; `analyses` stores
  `model_mode` (added automatically to older databases). CSV columns: Row, Label, Status, Detection score,
  Risk score, Attack family, Recommended action. PDF: mode, 5 KPIs, a 3-part status bar, status and family
  in the top rows, the distinct recommended actions with their row counts, the disclaimer; still one page.
- Results (real models, `data/demo_replay.csv`): hybrid 6 Attack / 4 Suspicious / 8 Normal; v1 only 6 Attack /
  12 Normal, same labels and scores.
- Tests: **209 passed** (API: hybrid export with status/family/action, status counts, old database
  upgraded; frontend: status of a row, counts, table and filter, tape, families, SHAP items, finding,
  mode, v1 only not claiming 0 suspicious). AppTest: hybrid response, contract-only (v1 fallback)
  response and no re-readable file: 0 exceptions.
- Screenshots (Edge headless, demo_replay.csv): hybrid dark and light, a Suspicious row, v1 only, the
  "no model" error, the PDF. Fixed: the long Suspicious pill overflowing into the SHAP column; v1 only
  showing "0 suspicious".
- Not checked by a person in a browser: clicking Upload/Analyze, picking rows in the inspector and the
  table filters by hand, the downloads, a real `v1_fallback` API (`D:\sentinelai-models` no longer has
  `pipeline.joblib`, so that API had no model; the fallback display was checked with AppTest).

### Step 3: verification before the demo (2026-11-28)

Live over HTTP on two real APIs (`SENTINEL_NOVELTY=1` and `=0`, real model files, `data/demo_replay.csv`),
compared with `models/v2/demo_replay_expected.json`, plus `tests/test_demo_replay.py` (8 tests, skipped
when the model files are absent; nothing under `ml/` or `models/` is touched).

| Check | Expected | Actual | |
|---|---|---|---|
| Rows | 18, in order 0 to 17 | 18, 0 to 17 | OK |
| Suspicious rows (hybrid) | exactly 4 (rows 2, 9, 14, 16 in the expected file) | 4: rows 2, 9, 14, 16 | OK |
| `label` vs expected | identical | identical (18/18) | OK |
| `attack_probability` vs expected | identical within 1e-9 | max difference 0.0 | OK |
| `risk_score` vs expected | identical | identical (18/18) | OK |
| status, family, source, action vs expected | identical | identical (18/18) | OK |
| `top_features` with `reason` | filled | 10/10 alerts explained, every `reason` filled, equal to the expected file | OK |
| `/health` hybrid | `model_mode: hybrid` | `hybrid`, `model_error: null` | OK |
| v1 only: suspicious rows | 0 | 0 (`novelty_enabled: false`, `anomaly_score: null`) | OK |
| v1 only: `label` and `attack_probability` vs hybrid | identical | identical (18/18, exact) | OK |
| Renamed column (`src_bytes` -> `source_bytes`) | 422 | 422, problem names `src_bytes` | OK |
| Empty file | 422 | 422 | OK |
| File over 10 MB (10.0 MB of demo rows) | 413 | 413 | OK |
| `pipeline.joblib` absent (temporary `MODELS_DIR`) | 503, `/health` `model_loaded: false` | 503, `model_loaded: false`, `model_error` names the missing file | OK |
| `/predict` time, hybrid (5 runs, after a warm-up) | measure | median **232 ms** (227-236) | - |
| `/predict` time, v1 only (5 runs, after a warm-up) | measure | median **204 ms** (198-205) | - |

Known difference, by design: the expected file holds SHAP for all 18 rows (`ml/demo_replay.py` explains
every row, including the 2 missed R2L attacks), while the API, through `HybridDetector.analyze`, explains
the alerts only. Normal rows, including the 2 missed attacks, have `top_features: null` in the dashboard.
Showing SHAP for them would need Person 1's agreement (the ML code is frozen).

Timing is measured over HTTP on the local machine, after one warm-up call (the first call also loads the
SHAP explainer). Tests: **217 passed**.

Backup copy (2026-11-28): `models/pipeline.joblib`, `models/v2/novelty_iforest.joblib` and
`models/v2/pipeline_multiclass.joblib` copied (not moved) to `D:\sentinelai-models\` (`v2\` recreated);
the three copies match their manifests.

## Step 6: English / French interface (frontend; optional `lang` on exports)

- `frontend/i18n.py`: one dictionary `{key: {"en": ..., "fr": ...}}` (254 keys) and `t(key, lang=None, **values)`.
  Every visible text of the console goes through it: navigation, titles, sentences, KPIs, filters, table
  headers, statuses, inspector, error cards, AI performance, History, About, the explainer boxes, chart
  axes, legends and hover text. English by default.
- Sidebar: Theme and Language (EN / FR) side by side; the language is kept in `st.session_state["lang"]`.
- French terms: Score de détection, Activité inconnue suspecte – à vérifier, Attaque, Normal, Action
  recommandée, Famille d'attaque. Kept in English: SHAP, F1, recall, FPR, KDDTest+, Hybrid; "threshold
  (seuil)" the first time on each screen, then "seuil".
- Left as the API wrote them (English): error details, `model_error`, recommended actions, SHAP `reason`
  texts and `metrics.json`'s note; the card titles around them are translated. Streamlit's own upload box
  text ("Drag and drop file here", "Browse files") cannot be translated in 1.41.
- Exports: `GET /export/{id}?lang=en|fr` (optional, `en` by default, `422` otherwise; contract updated).
  CSV header, PDF headings, KPI names and status names follow the language; the data does not change.
- Fixed during the checks: Streamlit identifies a widget by its label and displayed options, so a
  translated widget reset itself when the language changed (theme went back to Dark, the inspector back to
  row 1). Widgets now have a fixed hidden label, one key per language, and their value is kept in
  `session_state` to seed the other language. Checked in Edge: Light + FR keeps Light; the inspector keeps
  its row (4 Attack, 3 Suspicious) across the switch. Also fixed: the French PDF legend overlapped (items
  now sized to their text), "des Normal réelles" reworded.
- Tests: **223 passed** (every key has en and fr with the same placeholders; every key used in `frontend/`
  exists; French findings; French CSV/PDF; unknown `lang` -> 422). AppTest: Scan, AI performance, History,
  About in English and French: 0 exceptions.
- Screenshots (Edge headless, dark): Scan with `demo_replay.csv` in EN and FR (an Attack row and a
  Suspicious row), AI performance in FR, the French PDF.
- Not checked by a person in a browser: clicking EN / FR by hand (switched by script), the downloads in
  French, the History page in French with a click on a row (checked with AppTest only).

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
3. `GET /metrics` returns raw `metrics.json`, so there is no Pydantic model. Done this way on purpose
   in Step 5A: Person 1 adds extra keys (`threshold`, `family_recall`, `kddtest_21`, `sample_count`).

## Error format: proposal (to confirm with Person 1)

Keep FastAPI's default error body `{"detail": ...}`:

- **422** (invalid CSV): `detail` is a **list of problems**, one human-readable message per
  problem (missing column, wrong type, empty file, ...).
- **503** (model not loaded): `detail` is a single message saying what is missing and how to fix it.

`docs/integration-contract.md` is **not** changed yet. Once Person 1 agrees, update the contract
in its own commit.

## Dependencies on Person 1

Merged from `origin/feature/ai-ml` (`c58b09f`) into `feature/fullstack`, not yet into `main`:

| Artifact | Channel | Status |
|---|---|---|
| `models/schema.json` | Git | Published: 41 features, `dtype` int/float/category |
| `data/sample.csv` | Git | Published: 20 rows, 41 columns (labels in `data/sample_labels.csv`) |
| `models/config.json` | Git | Published: `xgboost`, `threshold` 0.4 |
| `models/metrics.json` | Git | Published |
| `models/pipeline.joblib` | Outside Git | Received, SHA-256 `31e336d9…527bf` matches `models/manifest.json` |
| `models/v2/novelty_iforest.joblib` | Outside Git | Received, SHA-256 `dc0307d9…f64ed` matches |
| `models/v2/pipeline_multiclass.joblib` | Outside Git | Received, SHA-256 `03a201c7…5871a` matches |

Person 1 built the pipeline with scikit-learn 1.5.2, xgboost 2.1.3 and joblib 1.4.2, the same versions as `requirements.txt`.

## Next step

1. Agree with Person 1 on `requirements.txt`: `fpdf2==2.8.3` and `pyarrow==18.1.0` (prepared, not committed).
2. Step 4: pull request from `feature/fullstack` (waiting for approval).
3. Agree with Person 1 on adding `trained_at` and `sha256` to `GET /health` (model card).
4. Ask Person 1 for expected scores on `data/sample.csv` to do a real score parity check.
