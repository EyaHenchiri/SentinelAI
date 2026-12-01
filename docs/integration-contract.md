# Integration Contract (ML <-> Backend)

This is the single source of truth between Person 1 (AI/ML) and Person 2 (Full Stack).
**Change it only by agreement, in its own commit, and tell the other person.**

## 1. Artifacts in `models/`

| File | Producer | Committed to Git? | Required |
|---|---|---|---|
| `pipeline.joblib` | `ml/train.py` | No (large) | Yes |
| `multiclass_pipeline.joblib` | `ml/train.py` | No (large) | Bonus |
| `metrics.json` | `ml/evaluate.py` | Yes | Yes |
| `schema.json` | `ml/train.py` | Yes | Yes |
| `config.json` | `ml/train.py` | Yes | Yes |

Each `*.joblib` file is a full scikit-learn `Pipeline` (preprocessing + model), so it
accepts **raw** feature columns. The backend never preprocesses on its own.
Share `.joblib` files outside Git (e.g. a shared drive) or retrain locally.

### `pipeline.joblib`
- Input: `pandas.DataFrame` with the 41 columns in `schema.json` (raw values, categoricals as strings).
- `predict_proba(X)[:, 1]` = probability of **Attack**.

### `multiclass_pipeline.joblib` (bonus)
- Same input. `predict(X)` returns one of: `normal`, `DoS`, `Probe`, `R2L`, `U2R`.

### `schema.json`
```json
{
  "n_features": 41,
  "features": [
    {"name": "duration", "dtype": "int"},
    {"name": "protocol_type", "dtype": "category", "values": ["icmp", "tcp", "udp"]},
    {"name": "service", "dtype": "category"},
    {"name": "flag", "dtype": "category"},
    {"name": "src_bytes", "dtype": "int"}
  ]
}
```
(Abbreviated; the real file lists all 41 features in `ml/preprocessing.py::FEATURE_COLUMNS` order.
`dtype` is one of `int`, `float`, `category`.)

### `config.json`
```json
{
  "selected_model": "xgboost",
  "threshold": 0.5,
  "trained_at": "2026-01-01T12:00:00Z",
  "random_state": 42,
  "multiclass_available": false
}
```
Example values only. The real `threshold` is tuned on the validation split.

### `metrics.json`
```json
{
  "evaluated_on": "KDDTest+",
  "selected_model": "xgboost",
  "binary": {
    "accuracy": null, "precision": null, "recall": null,
    "f1": null, "false_positive_rate": null,
    "confusion_matrix": {"tn": null, "fp": null, "fn": null, "tp": null}
  },
  "comparison": [
    {"model": "logistic_regression", "split": "validation", "f1": null, "recall": null, "false_positive_rate": null}
  ]
}
```
`null` = not computed yet. **Only real computed values are ever written here.**

## 2. CSV input format (uploads)

- Header row with the 41 feature names (order doesn't matter, names must match exactly).
- Extra columns `label` / `difficulty` are allowed and ignored for prediction.
- Validation errors return **HTTP 422** with a list of problems (missing columns, wrong types).

## 3. Shared `predict()` interface

`backend/prediction.py`:
```python
def predict(df: pandas.DataFrame) -> list[dict]:
    ...
```
Each dict:
```python
{"row": 0, "label": "Attack", "attack_probability": 0.93,
 "risk_score": 93, "attack_category": "DoS"}  # attack_category = None without multiclass
```
Rules:
- `label = "Attack"` if `attack_probability >= config["threshold"]` else `"Normal"`.
- `risk_score = round(attack_probability * 100)`, an int from 0 to 100.

Optional keys added by the hybrid detector (`ml.detector.HybridDetector`, see `docs/status-ml.md`,
"Integration guide"). They are present only when the detector runs (modes `hybrid` and `v1_only`
below); a `v1_fallback` answer has exactly the keys above. `label` and `attack_probability` are always
the frozen v1 values, in every mode.

| Key | Type | Meaning |
|---|---|---|
| `status` | `"normal_activity"` / `"detected_attack"` / `"suspicious_unknown"` | 3-state result |
| `status_label` | string | text from the detector |
| `anomaly_score`, `anomaly_threshold` | float or null | Isolation Forest novelty score (higher = more unusual) and its threshold; null when novelty is off |
| `detection_source` | `"xgboost"` / `"isolation_forest"` / `"both"` / null | which engine fired |
| `attack_category` | family or null | only for `detected_attack` |
| `recommended_action` | string | general defensive suggestion |
| `novelty_enabled` | bool | `SENTINEL_NOVELTY` at API start |
| `top_features[*]` | `{feature, value, direction?, feature_value?, reason?}` | SHAP top 5 (`value` in log-odds); `direction` is `"towards_attack"` / `"towards_normal"`; `feature_value` is a number or a text (category); `reason` is plain text |

`suspicious_unknown` means "needs review": the v1 model says Normal but the traffic is unusual. It is
not an attack and does not change `label`. `attack_probability` is not calibrated: show it as a
"Detection score", never as a probability.

## 4. API endpoints

Base URL (local): `http://127.0.0.1:8000`. Pydantic models live in `backend/schemas.py`.

### `GET /health` (implemented)
```json
{"status": "ok", "version": "0.1.0", "model_loaded": true, "model_mode": "hybrid", "model_error": null}
```
`model_mode` and `model_error` are optional additions:
- `"hybrid"`: v1 + Isolation Forest + multiclass + SHAP (`SENTINEL_NOVELTY=1`, the default);
- `"v1_only"`: the detector without novelty (`SENTINEL_NOVELTY=0`), no row is suspicious;
- `"v1_fallback"`: a v2 file is **absent** (or `MODELS_DIR` points outside `models/`), so the v1 model
  answers alone; `model_error` says why;
- `null` with `model_loaded: false`: nothing loaded and `/predict` answers `503`. This includes a model
  file whose SHA-256 does not match its manifest (it is never loaded); `model_error` says why.

### `POST /predict` (implemented)
Request: `multipart/form-data` with field `file` (CSV, section 2).
Response `200`:
```json
{
  "analysis_id": 1,
  "model": "xgboost",
  "threshold": 0.5,
  "summary": {"total": 3, "normal": 2, "attack": 1},
  "predictions": [
    {"row": 0, "label": "Normal", "attack_probability": 0.02, "risk_score": 2,
     "attack_category": null, "top_features": null}
  ]
}
```
Errors: `422` invalid CSV, `413` file too large, `503` model not loaded.
`top_features` (optional SHAP): `[{"feature": "src_bytes", "value": 0.41}]`, plus the optional keys of section 3.

### `GET /metrics` (implemented)
Returns the contents of `models/metrics.json`. `503` if the file is missing.

### `GET /models` (TODO)
```json
[
  {"name": "xgboost", "task": "binary", "available": true, "selected": true},
  {"name": "multiclass", "task": "multiclass", "available": false, "selected": false}
]
```

### `GET /history` (implemented)
```json
[{"id": 1, "created_at": "2026-01-01T12:00:00Z", "filename": "sample.csv", "total": 3, "attack": 1}]
```

### `GET /export/{id}` (implemented)
Query param `format=csv|pdf` (default `csv`). Returns the file for analysis `id`.
`404` if `id` doesn't exist.
Optional query param `lang=en|fr` (default `en`): language of the file's headings and labels only (CSV
header, PDF titles, status names). The data never changes; texts written by the model (recommended
actions) stay as they are. Any other value answers `422`.
