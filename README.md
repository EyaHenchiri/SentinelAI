# 🛡️ SentinelAI

AI-powered Intrusion Detection System. It classifies network connections from the
**NSL-KDD** dataset as **Normal** or **Attack** (multiclass attack type as a bonus),
with explainable predictions via SHAP.

> Status: project skeleton. Only `/health` and the landing page work. Everything marked
> `TODO` is planned. No model has been trained yet, and no metrics are reported.

## Tech stack

| Area | Tools |
|---|---|
| ML | Python, Pandas, NumPy, scikit-learn, XGBoost, SHAP, Joblib |
| Backend | FastAPI, Uvicorn, SQLite |
| Frontend | Streamlit, Plotly |
| Testing | Pytest |

## Installation

Requirements: Python 3.11, Git.

```bash
git clone https://github.com/EyaHenchiri/SentinelAI.git
cd SentinelAI
python -m venv .venv
```

Activate the virtual environment:

| OS | Command |
|---|---|
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |
| Windows (CMD) | `.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
pip install -r requirements.txt
```

Download the dataset into `data/raw/`. See [data/README.md](data/README.md).

## Running

Open two terminals from the project root (venv activated in both):

```bash
uvicorn backend.main:app --reload     # API  -> http://127.0.0.1:8000/docs
streamlit run frontend/app.py         # UI   -> http://localhost:8501
```

Tests:
```bash
pytest
```

ML pipeline (once implemented):
```bash
python -m ml.train       # train + compare models on KDDTrain+
python -m ml.evaluate    # final evaluation on KDDTest+ -> models/metrics.json
```

Google Colab (optional): upload the repo, run `pip install -r requirements.txt`, run
`python -m ml.train`, then download the files from `models/` into your local `models/`.

## Architecture

```
NSL-KDD ─► ml/ (preprocess → train → evaluate → explain) ─► models/*.joblib + *.json
                                                              │
                         frontend/ (Streamlit) ◄─HTTP─► backend/ (FastAPI) ◄─┘
                                                              │
                                                           SQLite
```

Details: [docs/architecture.md](docs/architecture.md) ·
Interfaces: [docs/integration-contract.md](docs/integration-contract.md) ·
Scope: [docs/requirements.md](docs/requirements.md)

## Project structure

```
data/       raw + processed datasets (git-ignored)
ml/         preprocessing, training, evaluation, SHAP
models/     trained pipelines + metrics/schema/config JSON
backend/    FastAPI app, prediction, schemas, SQLite
frontend/   Streamlit app, pages, assets
tests/      pytest suites
docs/       architecture, requirements, integration contract
```

## Collaboration workflow

| Person | Role | Branch | Owns |
|---|---|---|---|
| 1 | AI/ML | `feature/ai-ml` | `data/`, `ml/`, `models/` |
| 2 | Full Stack | `feature/fullstack` | `backend/`, `frontend/` |

```bash
# first time
git checkout -b feature/ai-ml          # or feature/fullstack
git push -u origin feature/ai-ml

# during the day
git add <files>
git commit -m "ml: add preprocessing pipeline"
git pull origin main                   # pick up the other person's merged work
git push

# integrate: open a Pull Request into main on GitHub, review, merge
```

Rules:
- Commit small and often. Merge into `main` at agreed checkpoints (e.g. every 4-6 h).
- Edit only your own folders. Agree on changes to `docs/` and `requirements.txt` first.
- Trained `.joblib` files are not in Git. Share them via a shared drive, or retrain locally.
- See [CLAUDE.md](CLAUDE.md) for the rules Claude Code follows in this repo.

## Evaluation

Metrics (Accuracy, Precision, Recall, F1, False Positive Rate, confusion matrix) will be
reported here **only after** running `ml/evaluate.py` on KDDTest+.

_Not yet computed._
