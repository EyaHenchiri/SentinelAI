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
    model_sha256 TEXT,
    model_mode TEXT
)
"""

_CREATE_PREDICTIONS = """
CREATE TABLE IF NOT EXISTS predictions (
    analysis_id        INTEGER NOT NULL REFERENCES analyses(id),
    row                INTEGER NOT NULL,
    label              TEXT    NOT NULL,
    attack_probability REAL    NOT NULL,
    risk_score         INTEGER NOT NULL,
    status             TEXT,
    attack_category    TEXT,
    recommended_action TEXT,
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


# Columns added after the first release, created on older databases at startup.
_ADDED_COLUMNS = {
    "analyses": ("model_sha256", "model_mode"),
    "predictions": ("status", "attack_category", "recommended_action"),
}


def init_db() -> None:
    """Create the tables if needed; add the newer columns to a database made by an older version."""
    with closing(_connect()) as conn, conn:  # close + commit
        conn.execute(_CREATE_ANALYSES)
        conn.execute(_CREATE_PREDICTIONS)
        for table, names in _ADDED_COLUMNS.items():
            existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            for name in names:
                if name not in existing:  # names come from the constant above, never from input
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} TEXT")


def save_analysis(
    filename: str,
    model: str,
    threshold: float,
    total: int,
    normal: int,
    attack: int,
    predictions: list[dict] | None = None,
    model_sha256: str | None = None,
    model_mode: str | None = None,
) -> int:
    """Store one analysis summary and its per-row results in one transaction; return its id."""
    init_db()
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with closing(_connect()) as conn, conn:  # close + commit (or rollback on error)
        cursor = conn.execute(
            "INSERT INTO analyses (created_at, filename, model, threshold, total, normal, attack, model_sha256, model_mode) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (created_at, filename, model, threshold, total, normal, attack, model_sha256, model_mode),
        )
        analysis_id = int(cursor.lastrowid)
        conn.executemany(
            "INSERT INTO predictions (analysis_id, row, label, attack_probability, risk_score, status, "
            "attack_category, recommended_action) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(analysis_id, p["row"], p["label"], float(p["attack_probability"]), int(p["risk_score"]),
              p.get("status"), p.get("attack_category"), p.get("recommended_action"))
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
            "SELECT row, label, attack_probability, risk_score, status, attack_category, recommended_action "
            "FROM predictions WHERE analysis_id = ? ORDER BY row",
            (analysis_id,),
        ).fetchall()
    return [dict(r) for r in rows]
