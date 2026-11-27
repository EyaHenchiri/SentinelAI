# Requirements

## Mandatory

| # | Requirement | Owner | Status |
|---|---|---|---|
| M1 | Use the NSL-KDD dataset | P1 | TODO |
| M2 | KDDTrain+ for training/validation only | P1 | TODO |
| M3 | KDDTest+ only for final evaluation | P1 | TODO |
| M4 | Train and compare at least 2 models (LR, RF, XGBoost) | P1 | TODO |
| M5 | No data leakage (fit transformers on training split only) | P1 | TODO |
| M6 | Save preprocessing + model together (`pipeline.joblib`) | P1 | TODO |
| M7 | Accuracy, Precision, Recall, F1, FPR, confusion matrix | P1 | TODO |
| M8 | Import and validate CSV files | P2 | TODO |
| M9 | Show individual predictions + Normal/Attack totals | P2 | TODO |
| M10 | Interactive charts (Plotly) | P2 | TODO |
| M11 | Reproducible local execution (pinned deps, fixed seed) | Both | In progress |
| M12 | Never fabricate metrics | Both | Ongoing |

## Planned (if time allows)

| # | Feature | Owner |
|---|---|---|
| B1 | Threshold optimization on the validation split | P1 |
| B2 | Multiclass: normal / DoS / Probe / R2L / U2R | P1 |
| B3 | SHAP explanations (global + per prediction) | P1 |
| B4 | Risk scores and visual alerts | P2 |
| B5 | Analysis history (SQLite) | P2 |
| B6 | CSV / PDF export | P2 |
| B7 | Dataset replay (stream rows to simulate live traffic) | P2 |

## Out of scope

Docker, Kubernetes, microservices, authentication, cloud deployment, real-time packet capture.
