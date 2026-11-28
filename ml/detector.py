"""SentinelAI hybrid detector: one call that returns everything the dashboard needs.

Owner: Person 1 (AI/ML). Used by Person 2's backend (optional, additive fields only).

    from ml.detector import HybridDetector
    detector = HybridDetector()                    # loads trusted artifacts once (SHA-256 checked)
    rows = detector.analyze(df, explain=True)      # df = validated 41-feature DataFrame

Backward compatibility: every row keeps the contract keys row, label, attack_probability,
risk_score, attack_category, top_features. "label" is still the frozen v1 decision
(score >= 0.4), so the existing API behaviour does not change. New keys are optional.

Safety switch: environment variable SENTINEL_NOVELTY (read when HybridDetector is created).
- "1" (default): hybrid mode, v1 XGBoost + Isolation Forest.
- "0": v1 only. The Isolation Forest is not loaded, anomaly_score is null and no row is
  ever "suspicious_unknown". Set it and restart the API; no code change needed.

Statuses:
- normal_activity     : v1 says Normal and the traffic is not unusual.
- detected_attack     : v1 XGBoost says Attack (score >= 0.4).
- suspicious_unknown  : v1 says Normal BUT the Isolation Forest finds the connection unusual
                        compared with normal training traffic. It needs a human review.
                        It is NOT proof of an attack, and NOT proof of a new attack type.
"""

import json
import os

import numpy as np
import pandas as pd

from ml.metrics import apply_threshold, attack_scores
from ml.preprocessing import FAMILIES, FEATURE_COLUMNS, MODELS_DIR

V2_DIR = MODELS_DIR / "v2"
STATUS_NAMES = {0: "normal_activity", 1: "detected_attack", 2: "suspicious_unknown"}
STATUS_LABELS = {
    "normal_activity": "Normal Activity",
    "detected_attack": "Detected Attack",
    "suspicious_unknown": "Suspicious Unknown Activity - Requires Manual Review",
}
# General defensive suggestions (decision support, not automated remediation).
ACTIONS = {
    "DoS": "Check traffic volume and rate limits on the target service; consider filtering the source.",
    "Probe": "Review exposed services and firewall rules; look for follow-up access attempts from the source.",
    "R2L": "Review authentication logs, failed logins and remote sessions; reset exposed credentials if needed.",
    "U2R": "Audit privileged accounts and recent privilege changes on the host; isolate it if root access is confirmed.",
    "attack_unknown_family": "Investigate the connection and the host logs; the attack family could not be identified reliably.",
    "suspicious_unknown": "Manual review: compare with the host's usual traffic and logs before deciding. Not confirmed as an attack.",
    "normal_activity": "No action needed.",
}


def detection_source(xgb_flag: bool, anomalous: bool) -> str | None:
    if xgb_flag and anomalous:
        return "both"
    if xgb_flag:
        return "xgboost"
    if anomalous:
        return "isolation_forest"
    return None


def row_decision(xgb_flag: bool, anomalous: bool, family: str | None) -> dict:
    """Status, family shown to the analyst, source and recommended action for one row.

    The family is shown only for detected attacks, and only if the multiclass model agrees
    that it is an attack (family != normal). Otherwise it is left empty, never invented.
    """
    if xgb_flag:
        status = "detected_attack"
        shown = family if family in ACTIONS and family != "normal" else None
        action = ACTIONS[shown] if shown else ACTIONS["attack_unknown_family"]
    elif anomalous:
        status, shown, action = "suspicious_unknown", None, ACTIONS["suspicious_unknown"]
    else:
        status, shown, action = "normal_activity", None, ACTIONS["normal_activity"]
    return {"status": status, "status_label": STATUS_LABELS[status], "attack_category": shown,
            "detection_source": detection_source(xgb_flag, anomalous), "recommended_action": action}


NOVELTY_ENV = "SENTINEL_NOVELTY"


def novelty_enabled_from_env() -> bool:
    """SENTINEL_NOVELTY: 1/true/on (default) or 0/false/off. Anything else is an error."""
    value = os.environ.get(NOVELTY_ENV, "1").strip().lower()
    if value in {"1", "true", "on", "yes"}:
        return True
    if value in {"0", "false", "off", "no"}:
        return False
    raise ValueError(f"{NOVELTY_ENV} must be 0 or 1, got {value!r}")


class HybridDetector:
    """Frozen v1 XGBoost + Isolation Forest + multiclass family + optional SHAP."""

    def __init__(self, novelty: bool | None = None):
        from ml.evaluate_v2 import load_verified
        from ml.novelty import IFOREST_PATH, NOVELTY_CONFIG_PATH
        from ml.train_v2 import load_v1_frozen

        self.novelty_enabled = novelty_enabled_from_env() if novelty is None else bool(novelty)
        self.v1, self.threshold, self.v1_sha256 = load_v1_frozen()
        self.iforest, self.novelty_threshold = None, None
        if self.novelty_enabled:
            cfg = json.loads(NOVELTY_CONFIG_PATH.read_text())
            self.iforest = load_verified(IFOREST_PATH, cfg["iforest_sha256"])
            self.novelty_threshold = float(cfg["novelty_threshold"])
        manifest = json.loads((V2_DIR / "manifest.json").read_text())
        self.multiclass = load_verified(V2_DIR / "pipeline_multiclass.joblib",
                                        manifest["artifacts"]["multiclass"]["sha256"])
        self._explainer = None

    def analyze(self, X: pd.DataFrame, explain: bool = False, max_explained: int = 200) -> list[dict]:
        """One dict per row (row = 0-based position). Explains at most max_explained rows,
        prioritizing detected attacks, then suspicious rows."""
        from ml.novelty import novelty_scores

        X = X[FEATURE_COLUMNS]
        scores = attack_scores(self.v1, X)
        xgb_flag = apply_threshold(scores, self.threshold).astype(bool)
        if self.novelty_enabled:
            novelty = novelty_scores(self.iforest, X)
            anomalous = novelty > self.novelty_threshold
        else:
            novelty = [None] * len(X)
            anomalous = np.zeros(len(X), dtype=bool)
        family = np.array(FAMILIES)[self.multiclass.predict_proba(X).argmax(axis=1)]

        rows = []
        for i in range(len(X)):
            d = row_decision(bool(xgb_flag[i]), bool(anomalous[i]), str(family[i]))
            rows.append({
                "row": i,
                "label": "Attack" if xgb_flag[i] else "Normal",
                "attack_probability": float(scores[i]),  # contract name; NOT calibrated
                "risk_score": int(round(float(scores[i]) * 100)),
                "attack_category": d["attack_category"],
                "top_features": None,
                "status": d["status"], "status_label": d["status_label"],
                "anomaly_score": None if novelty[i] is None else float(novelty[i]),
                "anomaly_threshold": self.novelty_threshold,
                "novelty_enabled": self.novelty_enabled,
                "detection_source": d["detection_source"],
                "recommended_action": d["recommended_action"],
            })

        if explain:
            order = sorted(range(len(rows)), key=lambda i: {"detected_attack": 0, "suspicious_unknown": 1,
                                                            "normal_activity": 2}[rows[i]["status"]])
            chosen = [i for i in order if rows[i]["status"] != "normal_activity"][:max_explained]
            if chosen:
                if self._explainer is None:
                    from ml.explain import V1Explainer
                    self._explainer = V1Explainer()
                exps = self._explainer.explain_rows(X.iloc[chosen].reset_index(drop=True))
                for i, e in zip(chosen, exps):
                    rows[i]["top_features"] = e["top_features"]
        return rows
