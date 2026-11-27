# Models

Artifacts produced by `ml/train.py` and `ml/evaluate.py`. Format is defined in
[`docs/integration-contract.md`](../docs/integration-contract.md).

| File | In Git? |
|---|---|
| `pipeline.joblib` | No (large; share outside Git or retrain) |
| `multiclass_pipeline.joblib` | No |
| `metrics.json` | Yes |
| `schema.json` | Yes |
| `config.json` | Yes |

Regenerate:
```bash
python -m ml.train
python -m ml.evaluate
```

Also committed: `validation_metrics.json` (full validation comparison) and `manifest.json`
(checksums, versions, split, selection criterion). Not committed: `pipeline_<model>.joblib` (candidates).

Current frozen model: xgboost @ threshold 0.4. See [`docs/status-ml.md`](../docs/status-ml.md) for
the real results and the SHA-256 of `pipeline.joblib`.
