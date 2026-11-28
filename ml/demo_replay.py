"""Build the demo file: replay of a public dataset, rows selected for demonstration.

Owner: Person 1 (AI/ML).
Run:   python -m ml.demo_replay

DISPLAY ONLY. Rows are picked from KDDTest+ by their (already frozen) model outcome so the
demo shows every case, including an honest failure. Nothing here changes or tunes a model,
and these rows are NOT an evaluation (the selection is deliberately not random).

Writes:
- data/demo_replay.csv           41 features + header (upload this in the app)
- data/demo_replay_labels.csv    ground truth + why each row was selected (never model input)
- models/v2/demo_replay_expected.json  detector output (hybrid mode) + SHAP for every row
"""

import numpy as np
import pandas as pd

from ml.detector import HybridDetector
from ml.explain import V1Explainer
from ml.prepare_data import write_json
from ml.preprocessing import (FEATURE_COLUMNS, LABEL_COLUMN, MODELS_DIR, PROJECT_ROOT, RANDOM_STATE,
                              TEST_FILE, load_raw, to_attack_category)

CSV_PATH = PROJECT_ROOT / "data" / "demo_replay.csv"
LABELS_PATH = PROJECT_ROOT / "data" / "demo_replay_labels.csv"
EXPECTED_PATH = MODELS_DIR / "v2" / "demo_replay_expected.json"
DESCRIPTION = "replay of a public dataset (NSL-KDD KDDTest+), rows selected for demonstration"

# (group name, how many rows)
PLAN = [
    ("normal_correct", 6),             # normal traffic, status normal_activity
    ("attack_detected", 6),            # true attack, v1 says Attack (mixed families)
    ("suspicious_true_attack", 3),     # v1 says Normal, IForest flags it, really an attack
    ("suspicious_false_alarm", 1),     # flagged as suspicious but really normal (honest)
    ("missed_r2l", 2),                 # R2L attack that nobody detects (honest failure)
]


def assign_groups(fam: pd.Series, status: pd.Series) -> pd.Series:
    """Group of each test row from its true family and the frozen detector status."""
    attack = fam != "normal"
    g = pd.Series(None, index=fam.index, dtype=object)
    g[~attack & (status == "normal_activity")] = "normal_correct"
    g[attack & (status == "detected_attack")] = "attack_detected"
    g[attack & (status == "suspicious_unknown")] = "suspicious_true_attack"
    g[~attack & (status == "suspicious_unknown")] = "suspicious_false_alarm"
    g[(fam == "R2L") & (status == "normal_activity")] = "missed_r2l"
    return g


def pick(df: pd.DataFrame, groups: pd.Series, fam: pd.Series) -> pd.Index:
    rng = np.random.default_rng(RANDOM_STATE)
    chosen = []
    for name, n in PLAN:
        idx = groups.index[groups == name]
        if name == "attack_detected":  # one or two per family, if available
            per_fam = [idx[fam[idx] == f] for f in ["DoS", "Probe", "R2L", "U2R"]]
            idx_sel = [rng.choice(p) for p in per_fam if len(p)]
            rest = idx.difference(idx_sel)
            idx_sel += list(rng.choice(rest, size=n - len(idx_sel), replace=False))
        else:
            if len(idx) < n:
                raise RuntimeError(f"Not enough rows for {name}: {len(idx)}")
            idx_sel = list(rng.choice(idx, size=n, replace=False))
        chosen += [(i, name) for i in idx_sel]
    return chosen


def main() -> None:
    test = load_raw(TEST_FILE)
    X = test[FEATURE_COLUMNS]
    fam = to_attack_category(test[LABEL_COLUMN])
    detector = HybridDetector(novelty=True)
    status = pd.Series([r["status"] for r in detector.analyze(X)], index=test.index)
    groups = assign_groups(fam, status)

    chosen = pick(test, groups, fam)
    order = [i for i, _ in chosen]
    rng = np.random.default_rng(RANDOM_STATE)
    perm = rng.permutation(len(order))  # shuffle so the demo does not look staged
    order = [order[p] for p in perm]
    reason = {i: name for i, name in chosen}

    demo_X = X.loc[order].reset_index(drop=True)
    demo_X.to_csv(CSV_PATH, index=False)
    pd.DataFrame({"row": range(len(order)), "label": test.loc[order, LABEL_COLUMN].to_numpy(),
                  "family": fam.loc[order].to_numpy(), "selected_as": [reason[i] for i in order],
                  "source": DESCRIPTION}).to_csv(LABELS_PATH, index=False)

    rows = detector.analyze(demo_X, explain=True)
    shap_all = V1Explainer().explain_rows(demo_X)  # SHAP for every row, incl. missed attacks
    for r, e in zip(rows, shap_all):
        r["top_features"] = e["top_features"]
        r["ground_truth_family"] = str(fam.loc[order[r["row"]]])
        r["selected_as"] = reason[order[r["row"]]]
    write_json(EXPECTED_PATH, {"description": DESCRIPTION,
                               "note": "Display only. Not an evaluation: rows were selected by outcome.",
                               "mode": "hybrid (SENTINEL_NOVELTY=1)", "rows": rows})
    print(f"{DESCRIPTION}: {len(order)} rows")
    for r in rows:
        print(f"  row {r['row']:2d} {r['selected_as']:24s} truth={r['ground_truth_family']:6s} -> "
              f"{r['status']:18s} family={r['attack_category']} source={r['detection_source']} "
              f"score={r['attack_probability']:.3f}")
    print(f"Wrote {CSV_PATH.relative_to(PROJECT_ROOT)}, {LABELS_PATH.relative_to(PROJECT_ROOT)}, "
          f"{EXPECTED_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
