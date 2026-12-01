"""Explainability for the frozen v1 XGBoost with SHAP (TreeSHAP, XGBoost built-in).

Owner: Person 1 (AI/ML).
Run:   python -m ml.explain    (writes models/v2/shap_explanations.json)

What the numbers mean:
- SHAP values are in LOG-ODDS of the Attack class (the XGBoost margin), NOT probabilities.
  base_value + sum(contributions) = model margin; sigmoid(margin) = attack_score.
- Positive value -> pushes the score towards Attack; negative -> towards Normal.
- One-hot columns (e.g. service_http, service_ftp...) are summed back into their original
  feature (service), which is exact because SHAP values are additive.
- A contribution explains what THE MODEL used. It does not prove what caused an attack.

Backend use (Person 2):
    from ml.explain import V1Explainer
    explainer = V1Explainer()               # loads v1 once, after the SHA-256 check
    explainer.explain_rows(df, top_k=5)     # df = validated 41-feature DataFrame
Each row's "top_features" keeps the contract keys {"feature", "value"} and adds optional
keys (direction, feature_value, reason). Ignore unknown keys and nothing breaks.
"""

import time

import numpy as np
import pandas as pd

from ml.preprocessing import CATEGORICAL_COLUMNS, FEATURE_COLUMNS, MODELS_DIR, PROJECT_ROOT
from ml.prepare_data import write_json

SHAP_PATH = MODELS_DIR / "v2" / "shap_explanations.json"
UNITS = "log-odds of Attack (not a probability)"
DISCLAIMER = ("Contributions describe how the model reached its score. They are not proof of "
              "the cause of an attack.")

# Plain-language meaning of each feature + the security context it is often linked to.
# Wording stays cautious on purpose ("often seen in"), never "proves".
FEATURE_TEXT = {
    "duration": ("connection duration (seconds)", "long sessions can indicate interactive remote access"),
    "protocol_type": ("network protocol", "some attacks use a specific protocol (e.g. ICMP for smurf/ping sweeps)"),
    "service": ("destination service", "some services are typical targets (e.g. private ports for SYN floods, ftp/telnet for remote access)"),
    "flag": ("connection status flag", "S0/REJ/RSTO flags mean failed or refused connections, often seen in floods and scans"),
    "src_bytes": ("bytes sent by the source", "unusual payload sizes appear in floods, buffer overflows or data transfers"),
    "dst_bytes": ("bytes sent back by the destination", "very small replies are common in scans and floods"),
    "land": ("same source and destination host/port", "a classic sign of the 'land' DoS attack"),
    "wrong_fragment": ("number of wrong fragments", "malformed fragments are typical of teardrop/pod DoS attacks"),
    "urgent": ("number of urgent packets", "rarely used by normal traffic"),
    "hot": ("number of 'hot' indicators (sensitive actions)", "often seen in remote-access and privilege-escalation attempts"),
    "num_failed_logins": ("failed login attempts", "often seen in password guessing"),
    "logged_in": ("successful login (1 = yes)", "attacks that need a session vs. attacks that never log in"),
    "num_compromised": ("number of 'compromised' conditions", "often seen after a successful intrusion"),
    "root_shell": ("root shell obtained (1 = yes)", "a strong sign of privilege escalation (U2R)"),
    "su_attempted": ("'su root' attempted", "often seen in privilege-escalation attempts"),
    "num_root": ("number of root accesses", "often seen in privilege escalation"),
    "num_file_creations": ("number of file creations", "can indicate installing tools after access"),
    "num_shells": ("number of shell prompts", "can indicate interactive control of a host"),
    "num_access_files": ("operations on access-control files", "can indicate tampering with permissions"),
    "num_outbound_cmds": ("outbound commands in an ftp session", "constant (0) in the training data"),
    "is_host_login": ("login is a 'host' login", "rare in the training data"),
    "is_guest_login": ("guest login (1 = yes)", "guest/anonymous ftp is often used by warez attacks"),
    "count": ("connections to the same host in the last 2 seconds", "a very high count is typical of floods (DoS)"),
    "srv_count": ("connections to the same service in the last 2 seconds", "a very high count is typical of floods (DoS)"),
    "serror_rate": ("share of SYN errors to the same host", "high values are typical of SYN floods"),
    "srv_serror_rate": ("share of SYN errors to the same service", "high values are typical of SYN floods"),
    "rerror_rate": ("share of REJ (refused) errors to the same host", "high values are typical of port scans"),
    "srv_rerror_rate": ("share of REJ errors to the same service", "high values are typical of port scans"),
    "same_srv_rate": ("share of connections to the same service", "low values mean many services are contacted, as in scans"),
    "diff_srv_rate": ("share of connections to different services", "high values are typical of port scans"),
    "srv_diff_host_rate": ("share of connections to different hosts", "high values are typical of host sweeps"),
    "dst_host_count": ("connections to the same destination host (last 100)", "describes how busy the target host is"),
    "dst_host_srv_count": ("connections to the same destination service (last 100)", "low values with a high host count suggest scanning"),
    "dst_host_same_srv_rate": ("share of the host's connections to the same service", "low values suggest service scanning"),
    "dst_host_diff_srv_rate": ("share of the host's connections to different services", "high values suggest service scanning"),
    "dst_host_same_src_port_rate": ("share of the host's connections from the same source port", "high values are often seen in scans and floods"),
    "dst_host_srv_diff_host_rate": ("share of the service's connections from different hosts", "high values can indicate sweeps"),
    "dst_host_serror_rate": ("share of SYN errors at the destination host", "high values are typical of SYN floods"),
    "dst_host_srv_serror_rate": ("share of SYN errors at the destination service", "high values are typical of SYN floods"),
    "dst_host_rerror_rate": ("share of REJ errors at the destination host", "high values are typical of scans"),
    "dst_host_srv_rerror_rate": ("share of REJ errors at the destination service", "high values are typical of scans"),
}
assert set(FEATURE_TEXT) == set(FEATURE_COLUMNS)


def original_feature(transformed_name: str) -> str:
    """'cat__service_http' -> 'service', 'num__src_bytes' -> 'src_bytes'."""
    prefix, _, rest = transformed_name.partition("__")
    if prefix == "num":
        return rest
    for col in CATEGORICAL_COLUMNS:
        if rest.startswith(col + "_"):
            return col
    raise ValueError(f"Cannot map transformed feature {transformed_name!r}")


def aggregate_to_original(shap_values: np.ndarray, transformed_names) -> pd.DataFrame:
    """Sum one-hot SHAP columns back into the 41 original features (rows x 41)."""
    groups = [original_feature(n) for n in transformed_names]
    df = pd.DataFrame(shap_values, columns=groups)
    return df.T.groupby(level=0).sum().T[FEATURE_COLUMNS]


def reason_text(feature: str, feature_value, contribution: float) -> str:
    """One cautious, human-readable sentence for an analyst."""
    meaning, context = FEATURE_TEXT[feature]
    towards = "Attack" if contribution > 0 else "Normal"
    if isinstance(feature_value, float):
        feature_value = round(feature_value, 3)
    return f"{meaning} = {feature_value}: pushes the score towards {towards}. Context: {context}."


def top_contributions(row_shap: pd.Series, row_values: pd.Series, top_k: int = 5) -> list[dict]:
    """Top-k features by |contribution| for one row, contract-compatible dicts."""
    order = row_shap.abs().sort_values(ascending=False).index[:top_k]
    out = []
    for feat in order:
        v = float(row_shap[feat])
        raw = row_values[feat]
        raw = raw.item() if hasattr(raw, "item") else raw
        out.append({"feature": feat, "value": round(v, 4),
                    "direction": "towards_attack" if v > 0 else "towards_normal",
                    "feature_value": raw, "reason": reason_text(feat, raw, v)})
    return out


class V1Explainer:
    """Loads the frozen v1 once (SHA-256 checked) and explains its decisions."""

    def __init__(self):
        from ml.train_v2 import load_v1_frozen

        self.pipeline, self.threshold, self.pipeline_sha256 = load_v1_frozen()
        self.preprocess = self.pipeline.named_steps["preprocess"]
        self.booster = self.pipeline.named_steps["model"].get_booster()
        self.names = self.preprocess.get_feature_names_out()
        self.base_value = None

    def _shap(self, X: pd.DataFrame) -> pd.DataFrame:
        """TreeSHAP values via XGBoost's built-in implementation (pred_contribs).

        Chosen over shap.TreeExplainer (shap 0.46) because it matches the served
        predict_proba score to ~1e-6, while shap 0.46 differed by up to 1e-3 on this model.
        Last column = bias (base value).
        """
        import xgboost as xgb

        Xt = self.preprocess.transform(X[FEATURE_COLUMNS])
        contribs = self.booster.predict(xgb.DMatrix(Xt), pred_contribs=True)
        self.base_value = float(contribs[0, -1])
        return aggregate_to_original(contribs[:, :-1], self.names)

    def explain_rows(self, X: pd.DataFrame, top_k: int = 5) -> list[dict]:
        """Local explanations. Rows are 0-based positions in X (same as the API 'row')."""
        from ml.metrics import attack_scores

        contrib = self._shap(X)
        scores = attack_scores(self.pipeline, X[FEATURE_COLUMNS])
        out = []
        for i in range(len(X)):
            out.append({"row": i, "attack_score": float(scores[i]),
                        "label": "Attack" if scores[i] >= self.threshold else "Normal",
                        "base_value": round(self.base_value, 4),
                        "top_features": top_contributions(contrib.iloc[i], X.iloc[i], top_k)})
        return out

    def explain_global(self, X: pd.DataFrame, top_k: int = 15) -> list[dict]:
        """Global importance = mean |contribution| per original feature over X."""
        contrib = self._shap(X)
        imp = contrib.abs().mean().sort_values(ascending=False)
        signed = contrib.mean()
        return [{"feature": f, "mean_abs_contribution": round(float(imp[f]), 4),
                 "mean_contribution": round(float(signed[f]), 4),
                 "meaning": FEATURE_TEXT[f][0]} for f in imp.index[:top_k]]


def benchmark(explainer: V1Explainer, X: pd.DataFrame, repeats: int = 30) -> dict:
    """Median latency for 1 row and throughput for a batch (this PC, CPU)."""
    one = X.iloc[[0]]
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        explainer.explain_rows(one)
        times.append(time.perf_counter() - t0)
    batch = X.iloc[:1000]
    t0 = time.perf_counter()
    explainer.explain_rows(batch)
    batch_s = time.perf_counter() - t0
    return {"single_row_median_ms": round(1000 * float(np.median(times)), 2),
            "batch_rows": len(batch), "batch_seconds": round(batch_s, 3),
            "rows_per_second": round(len(batch) / batch_s, 1)}


def main() -> None:
    from ml.preprocessing import TRAIN_FILE, load_raw, split_train_validation, validate_features

    explainer = V1Explainer()
    _, val_df = split_train_validation(load_raw(TRAIN_FILE))
    background = val_df.sample(n=2000, random_state=42)[FEATURE_COLUMNS]  # validation only
    sample = validate_features(pd.read_csv(PROJECT_ROOT / "data" / "sample.csv"))

    global_imp = explainer.explain_global(background)
    rows = explainer.explain_rows(sample)
    bench = benchmark(explainer, background)

    write_json(SHAP_PATH, {
        "model": "v1_xgboost_frozen", "pipeline_sha256": explainer.pipeline_sha256,
        "threshold": explainer.threshold, "units": UNITS, "disclaimer": DISCLAIMER,
        "explainer": ("TreeSHAP computed by XGBoost (pred_contribs=True), exact for trees and "
                      "consistent with predict_proba; one-hot columns summed per feature"),
        "global_importance": {"rows": len(background), "source": "validation split of KDDTrain+",
                              "features": global_imp},
        "benchmark": bench,
        "sample_explanations": {"file": "data/sample.csv", "rows": rows},
    })
    print("Top global features:", [(g["feature"], g["mean_abs_contribution"]) for g in global_imp[:8]])
    print("Benchmark:", bench)
    r = rows[0]
    print(f"Row 0 ({r['label']}, score {r['attack_score']:.3f}):")
    for t in r["top_features"]:
        print("   ", t["feature"], t["value"], "|", t["reason"])
    print(f"Wrote {SHAP_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
