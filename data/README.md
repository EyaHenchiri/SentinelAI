# Data

Dataset files are **not committed** (see `.gitignore`). Each developer downloads them locally.

## NSL-KDD

Download from the official source (Canadian Institute for Cybersecurity, University of New Brunswick):
https://www.unb.ca/cic/datasets/nsl.html

Put these files in `data/raw/`:

| File | Use |
|---|---|
| `KDDTrain+.txt` | Training + validation split |
| `KDDTest+.txt` | **Final evaluation only.** Never train or tune on it |

Format: comma-separated, no header, 43 columns = 41 features + `label` + `difficulty`.
Column names are defined in `ml/preprocessing.py`.

## `data/processed/`

Optional intermediate files produced by `ml/`. Also git-ignored.
