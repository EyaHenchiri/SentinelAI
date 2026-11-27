# Architecture

```mermaid
flowchart LR
    A[data/raw<br/>KDDTrain+ / KDDTest+] --> B[ml/preprocessing.py]
    B --> C[ml/train.py<br/>LR, RF, XGBoost]
    C --> D[(models/<br/>pipeline.joblib<br/>config.json<br/>schema.json)]
    C --> E[ml/evaluate.py<br/>KDDTest+ only]
    E --> F[(models/metrics.json)]
    D --> G[backend/prediction.py<br/>predict]
    F --> H[backend/main.py<br/>FastAPI]
    G --> H
    H <--> I[(SQLite<br/>history)]
    H <-->|HTTP JSON| J[frontend/app.py<br/>Streamlit + Plotly]
```

## Layers

| Layer | Folder | Owner | Role |
|---|---|---|---|
| Data | `data/` | Person 1 | Raw NSL-KDD files (not in Git) |
| ML | `ml/` | Person 1 | Preprocess, train, evaluate, explain |
| Artifacts | `models/` | Person 1 | Saved pipelines + JSON contract files |
| API | `backend/` | Person 2 | Loads artifacts, serves predictions, stores history |
| UI | `frontend/` | Person 2 | Upload CSV, charts, alerts, export |

## Key design decisions

- **One pipeline per artifact.** Preprocessing and the model are saved together, so
  training and serving always transform data the same way (no skew).
- **Frontend talks only to the API.** Streamlit never loads the model directly.
- **The contract decouples the two developers.** Person 2 can build against the
  example JSON in `docs/integration-contract.md` before any model exists.
- **No Docker, no microservices.** Two local processes: `uvicorn` and `streamlit`.
