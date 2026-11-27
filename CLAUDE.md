# SentinelAI: Shared Instructions for Claude Code

AI-powered Intrusion Detection System on NSL-KDD. It classifies network connections as
Normal or Attack (multiclass is a bonus). 24-hour hackathon, 2 beginner developers.
**Keep it simple. Finish mandatory requirements before any bonus.**

## Ownership: stay in your lane

| Person | Branch | Owns | Do NOT edit |
|---|---|---|---|
| Person 1 (AI/ML) | `feature/ai-ml` | `data/`, `ml/`, `models/`, `tests/test_ml.py` | `backend/`, `frontend/` |
| Person 2 (Full Stack) | `feature/fullstack` | `backend/`, `frontend/`, `tests/test_api.py` | `ml/`, `data/`, `models/` |
| Shared | via PR to `main` | `docs/`, `README.md`, `CLAUDE.md`, `requirements.txt` | (agree first) |

If a task needs a change outside your area, stop and ask the user instead of editing.

## The contract is law

`docs/integration-contract.md` defines the artifacts, `predict()`, the CSV format and every
API schema. Code must match it. To change it: agree with the other developer, then update
the doc and `backend/schemas.py` in the same commit.

## Hard rules

1. **No data leakage.** Fit encoders/scalers only on the training split, inside a
   scikit-learn `Pipeline`. KDDTest+ is used **only** in `ml/evaluate.py`.
2. **Never fabricate metrics.** Every number in `models/metrics.json`, the README or the UI
   must come from actually running the code. Unknown means `null` or "not yet computed".
3. Save preprocessing + model together as one `Pipeline` in `models/*.joblib`.
4. Reproducibility: `random_state=42` everywhere; pin new deps in `requirements.txt`.
5. Never commit datasets, `.joblib` files, `.db` files, `.env` or virtualenvs.
6. Unfinished code: `raise NotImplementedError` + `# TODO(Person N): ...`.

## Coding style

- Python 3.11, type hints on public functions, short docstrings.
- Paths via `pathlib` relative to the project root. No hardcoded absolute paths.
- Run modules from the project root: `python -m ml.train`, `uvicorn backend.main:app`.
- Small functions, no premature abstraction, no new frameworks.
- Out of scope: Docker, Kubernetes, microservices, auth, cloud deployment.

## Commands

```bash
pip install -r requirements.txt
pytest                                # all tests
uvicorn backend.main:app --reload     # API on :8000 (docs at /docs)
streamlit run frontend/app.py         # UI on :8501
python -m ml.train                    # train (Person 1)
python -m ml.evaluate                 # final eval on KDDTest+ (Person 1)
```

## Before you say "done"

- `pytest` passes.
- Nothing outside your ownership area changed (`git status`).
- Contract still matches the code.
