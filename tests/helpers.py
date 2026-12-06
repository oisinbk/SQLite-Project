"""Small helpers shared by several test files (fixtures live in conftest.py)."""

import sqlite3

# Table and column names can't be ? parameters, so they go in with f-strings.
# Safe here: they come from the tests' own constants, never from a user.


def count_rows(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def insert_row(conn: sqlite3.Connection, table: str, row: dict) -> None:
    """INSERT one row given as {column: value}."""
    columns = ", ".join(row)
    placeholders = ", ".join(f":{column}" for column in row)
    conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", row)
