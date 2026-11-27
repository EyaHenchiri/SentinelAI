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

Nothing here has been generated yet.
