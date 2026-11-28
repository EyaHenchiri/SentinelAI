"""SQLite storage for analysis history and per-row results.

Owner: Person 2 (Full Stack).
Database file: env var DB_PATH, default sentinelai.db at the project root (git-ignored).
Stored: one summary per analysis and, per row, its label and scores. The uploaded traffic
features themselves are never stored. Every query is parameterized.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "sentinelai.db"

_CREATE_ANALYSES = """
CREATE TABLE IF NOT EXISTS analyses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT    NOT NULL,
    filename   TEXT    NOT NULL,
    model      TEXT    NOT NULL,
    threshold  REAL    NOT NULL,
    total      INTEGER NOT NULL,
    normal     INTEGER NOT NULL,
    attack     INTEGER NOT NULL,
    model_sha256 TEXT
)
"""

_CREATE_PREDICTIONS = """
CREATE TABLE IF NOT EXISTS predictions (
    analysis_id        INTEGER NOT NULL REFERENCES analyses(id),
    row                INTEGER NOT NULL,
    label              TEXT    NOT NULL,
    attack_probability REAL    NOT NULL,
    risk_score         INTEGER NOT NULL,
    PRIMARY KEY (analysis_id, row)
)
"""


def db_path() -> Path:
    """Database file: env var DB_PATH (relative paths start at the project root)."""
    path = Path(os.getenv("DB_PATH", str(DEFAULT_DB_PATH)))
    return path if path.is_absolute() else PROJECT_ROOT / path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the tables if needed; add model_sha256 to a database made by an older version."""
    with closing(_connect()) as conn, conn:  # close + commit
        conn.execute(_CREATE_ANALYSES)
        conn.execute(_CREATE_PREDICTIONS)
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(analyses)")}
        if "model_sha256" not in columns:
            conn.execute("ALTER TABLE analyses ADD COLUMN model_sha256 TEXT")


def save_analysis(
    filename: str,
    model: str,
    threshold: float,
    total: int,
    normal: int,
    attack: int,
    predictions: list[dict] | None = None,
    model_sha256: str | None = None,
) -> int:
    """Store one analysis summary and its per-row results in one transaction; return its id."""
    init_db()
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with closing(_connect()) as conn, conn:  # close + commit (or rollback on error)
        cursor = conn.execute(
            "INSERT INTO analyses (created_at, filename, model, threshold, total, normal, attack, model_sha256) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (created_at, filename, model, threshold, total, normal, attack, model_sha256),
        )
        analysis_id = int(cursor.lastrowid)
        conn.executemany(
            "INSERT INTO predictions (analysis_id, row, label, attack_probability, risk_score) VALUES (?, ?, ?, ?, ?)",
            [(analysis_id, p["row"], p["label"], float(p["attack_probability"]), int(p["risk_score"]))
             for p in predictions or []],
        )
        return analysis_id


def list_analyses() -> list[dict]:
    """All analyses for GET /history, newest first."""
    init_db()
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT id, created_at, filename, total, attack FROM analyses ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_analysis(analysis_id: int) -> dict | None:
    """One analysis summary, or None if the id does not exist."""
    init_db()
    with closing(_connect()) as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
    return dict(row) if row else None


def get_predictions(analysis_id: int) -> list[dict]:
    """Stored per-row results of one analysis, in file order."""
    init_db()
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT row, label, attack_probability, risk_score FROM predictions WHERE analysis_id = ? ORDER BY row",
            (analysis_id,),
        ).fetchall()
    return [dict(r) for r in rows]
