"""Explainability with SHAP.

Owner: Person 1 (AI/ML).

TODO(Person 1):
- Global: top features by mean |SHAP value| on a sample of the validation set.
- Local: top contributing features for a single prediction, so the backend
  can return them in POST /predict (see docs/integration-contract.md).
- For tree models use shap.TreeExplainer on the transformed features.
"""


def explain_global(pipeline, X_sample, top_k: int = 10):
    raise NotImplementedError("TODO: implement global SHAP explanation")


def explain_instance(pipeline, x_row, top_k: int = 5):
    raise NotImplementedError("TODO: implement local SHAP explanation")
