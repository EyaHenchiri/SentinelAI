# 🛡️ SentinelAI

AI-powered Intrusion Detection System. It classifies network connections from the
**NSL-KDD** dataset as **Normal** or **Attack** (multiclass attack type as a bonus),
with explainable predictions via SHAP.

Built in 12 hours at the **Hackathon Cybersécurité & Intelligence Artificielle**.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/EyaHenchiri/SentinelAI/blob/main/SentinelAI_Full_Pipeline.ipynb)

## 📎 Resources

| Resource | Link |
|---|---|
| 🎥 Demo video | Loading |
| 📓 Full ML pipeline (EDA → validation → training → test → hybrid → SHAP) | [notebooks/SentinelAI_Full_Pipeline.ipynb](notebooks/SentinelAI_Full_Pipeline.ipynb) · [Open in Colab](https://colab.research.google.com/github/EyaHenchiri/SentinelAI/blob/main/SentinelAI_Full_Pipeline.ipynb) |
| 📊 Presentation (PDF) | [docs/SentinelAI_presentation.pdf](SentinelAI_presentation.pdf) |
| 📋 Cahier des charges (challenge spec) | [docs/cahier_des_charges.html](cahier_des_charges.html) · [view rendered](https://htmlpreview.github.io/?https://github.com/EyaHenchiri/SentinelAI/blob/main/cahier_des_charges.html) |

## Key results

The notebook reproduces every number below (seed 42, scikit-learn 1.5.2, XGBoost 2.1.3).

| Metric | Validation (v1) | KDDTest+ (v1 XGBoost) | KDDTest+ (hybrid XGBoost + Isolation Forest) |
|---|---:|---:|---:|
| F1 | 0.9992 | 0.791 | **0.829** |
| Recall | 0.9993 | 0.668 | **0.724** |
| Precision | — | 0.969 | 0.969 |
| False positive rate | 0.08 % | 2.81 % | 3.05 % |
| Never-seen attack types detected | — | 0.415 | **0.600** |

- Model selection rule fixed in advance: highest validation F1 with validation FPR ≤ 1 %
  → XGBoost, threshold 0.40. KDDTest+ was used once, after freezing (joblib + SHA-256 manifest).
- Generalization study inside KDDTrain+ (Leave-One-Attack-Type-Out / Leave-One-Family-Out)
  showed the classifier memorizes known attacks; the Isolation Forest, trained on normal
  traffic only, adds +11.2 pp (LOAO) and +19.9 pp (LOFO) detection of held-out attacks.
- Every alert comes with its top-5 TreeSHAP reasons.
- Main remaining weakness, stated openly: R2L detection on the test set (≈ 0.07).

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

Google Colab: open [notebooks/SentinelAI_Full_Pipeline.ipynb](SentinelAI_Full_Pipeline.ipynb)
with the badge above and choose *Runtime → Run all* (~6–10 min on a free CPU). It downloads
NSL-KDD itself and replays the whole pipeline step by step.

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
docs/       architecture, requirements, integration contract, presentation PDF, cahier des charges
notebooks/  SentinelAI_Full_Pipeline.ipynb (Colab, full documented pipeline)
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

KDDTest+ confusion matrix (v1, threshold 0.40, 22,544 connections):

|  | Predicted Normal | Predicted Attack |
|---|---:|---:|
| **Actual Normal** | 9,438 | 273 |
| **Actual Attack** | 4,257 | 8,576 |

Detection by family on KDDTest+: DoS 0.873 · Probe 0.774 · R2L 0.064 · U2R 0.075.
Full results and their sources: [docs/v2_results.md](docs/v2_results.md),
[docs/slides_numbers.md](docs/slides_numbers.md), and the Colab notebook above.
