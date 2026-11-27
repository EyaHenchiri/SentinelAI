"""SQLite storage for analysis history.

Owner: Person 2 (Full Stack).
Database file: sentinelai.db at the project root (git-ignored).

TODO(Person 2):
- init_db(): create table `analyses`
  (id INTEGER PK, created_at TEXT, filename TEXT, total INT, attack INT, results_json TEXT)
- save_analysis(...) -> id
- list_analyses() -> list of rows
- get_analysis(id)
Use the standard-library sqlite3 module (no ORM needed).
"""

from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "sentinelai.db"
