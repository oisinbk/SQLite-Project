"""Database helpers: one place for connecting to SQLite and running SQL."""

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).parent
DB_PATH = PROJECT_DIR / "data" / "app.db"
SCHEMA_PATH = PROJECT_DIR / "schema.sql"


def connect() -> sqlite3.Connection:
    """Open the database for reading and writing, with the settings every
    writing connection needs."""
    DB_PATH.parent.mkdir(exist_ok=True)  # data/ is not in git, so a fresh server lacks it
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")  # readers don't block writers
    conn.execute("PRAGMA foreign_keys=ON;")  # SQLite has them OFF by default
    return conn


def connect_read_only() -> sqlite3.Connection:
    """Open the database for reading only: SQLite itself rejects any write
    ("attempt to write a readonly database")."""
    if not DB_PATH.exists():  # mode=ro can't create the file
        raise FileNotFoundError(
            f"{DB_PATH} not found. Run `uv run python generate_data.py` first."
        )
    # mode=ro is a URI option, so the path is passed as a file: URI.
    return sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True, check_same_thread=False)


def query(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a SELECT and return the result as a DataFrame.
    Always pass user input through `params` (the ? placeholders), never f-strings."""
    return pd.read_sql_query(sql, conn, params=params)


def init_db() -> None:
    """Create the database file and apply schema.sql."""
    DB_PATH.parent.mkdir(exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")
