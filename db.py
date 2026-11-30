"""Database helpers: one place for connecting to SQLite and running SQL."""

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
DB_PATH = ROOT / "data" / "app.db"
SCHEMA_PATH = ROOT / "schema.sql"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")  # readers don't block writers
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def query(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run a SELECT and return the result as a DataFrame.
    Always pass user input through `params` (the ? placeholders), never f-strings."""
    return pd.read_sql_query(sql, conn, params=params)


def init_db(with_sample_data: bool = True) -> None:
    """Create the database file and tables from schema.sql."""
    DB_PATH.parent.mkdir(exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        empty = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0
        if with_sample_data and empty:
            conn.executemany(
                "INSERT INTO products (name, category, price) VALUES (?, ?, ?)",
                [
                    ("Laptop", "Electronics", 899.0),
                    ("Headphones", "Electronics", 59.9),
                    ("Desk Chair", "Furniture", 149.0),
                    ("Bookshelf", "Furniture", 79.5),
                    ("Coffee Beans", "Groceries", 12.0),
                ],
            )


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")
