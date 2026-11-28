"""One-click demo datasets for the Scan page. This list is the only place they are defined.

Owner: Person 2 (Full Stack). Each entry is sent to POST /predict like an upload. Paths are relative to the
project root and only read (data/demo_replay.csv is Person 1's file, never copied). The "too large" file
is built in memory when clicked, so no big file is committed.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOO_LARGE_BYTES = 11 * 1024 * 1024  # over the API's 10 MB limit

# key: i18n prefix (demo.<key>.label / demo.<key>.desc); kind: "valid" or "error" (shown as an error test).
DEMO_DATASETS: list[dict] = [
    {"key": "hybrid", "kind": "valid", "path": "data/demo_replay.csv"},
    {"key": "mixed", "kind": "valid", "path": "tests/fixtures/sample.csv"},
    {"key": "missing_column", "kind": "error", "path": "frontend/demo_data/10_invalid_missing_column.csv"},
    {"key": "rate_above_1", "kind": "error", "path": "frontend/demo_data/19_invalid_rate_above_1.csv"},
    {"key": "infinite", "kind": "error", "path": "frontend/demo_data/16_invalid_infinite_value.csv"},
    {"key": "too_large", "kind": "error", "path": None, "generate": "too_large"},
]


def too_large_csv(base: Path | None = None, size: int = TOO_LARGE_BYTES) -> bytes:
    """A valid-looking CSV just over `size` bytes: the sample's header and rows repeated."""
    lines = (base or PROJECT_ROOT / "tests/fixtures/sample.csv").read_text(encoding="utf-8").splitlines()
    body = ("\n".join(lines[1:]) + "\n").encode()
    return (lines[0] + "\n").encode() + body * (size // len(body) + 1)


def dataset_bytes(entry: dict) -> tuple[str, bytes]:
    """(file name, content) to send for one demo entry."""
    if entry.get("generate") == "too_large":
        return "too_large_11MB.csv", too_large_csv()
    path = PROJECT_ROOT / entry["path"]
    return path.name, path.read_bytes()
