"""SQLite storage for analysis history.

Owner: Person 2 (Full Stack).
Database file: env var DB_PATH, default sentinelai.db at the project root (git-ignored).
Only the analysis summary is stored, never the uploaded traffic rows.

TODO(Person 2): list_analyses() and get_analysis(id) for GET /history and GET /export/{id}.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "sentinelai.db"

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS analyses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT    NOT NULL,
    filename   TEXT    NOT NULL,
    model      TEXT    NOT NULL,
    threshold  REAL    NOT NULL,
    total      INTEGER NOT NULL,
    normal     INTEGER NOT NULL,
    attack     INTEGER NOT NULL
)
"""


def db_path() -> Path:
    """Database file: env var DB_PATH (relative paths start at the project root)."""
    path = Path(os.getenv("DB_PATH", str(DEFAULT_DB_PATH)))
    return path if path.is_absolute() else PROJECT_ROOT / path


def init_db() -> None:
    """Create the `analyses` table if it does not exist."""
    with closing(sqlite3.connect(db_path())) as conn, conn:  # close + commit
        conn.execute(_CREATE_TABLE)


def save_analysis(filename: str, model: str, threshold: float, total: int, normal: int, attack: int) -> int:
    """Store one analysis summary and return its id."""
    init_db()
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with closing(sqlite3.connect(db_path())) as conn, conn:  # close + commit
        cursor = conn.execute(
            "INSERT INTO analyses (created_at, filename, model, threshold, total, normal, attack) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (created_at, filename, model, threshold, total, normal, attack),
        )
        return int(cursor.lastrowid)
