"""Database helpers: one place for connecting to SQLite and running SQL."""

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).parent
DB_PATH = PROJECT_DIR / "data" / "app.db"
SCHEMA_PATH = PROJECT_DIR / "schema.sql"


def connect() -> sqlite3.Connection:
    """Open the database with the settings every connection needs."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")  # readers don't block writers
    conn.execute("PRAGMA foreign_keys=ON;")  # SQLite has them OFF by default
    return conn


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
