"""Run SQL typed by a visitor, safely: SELECT only, read-only, limited rows and time.

Each limit is enforced by SQLite itself, not by checking the SQL text:
- read-only connection: SQLite refuses every write.
- authorizer: SQLite asks before each action in the query; only reading is allowed,
  so INSERT, UPDATE, DELETE, CREATE, DROP, PRAGMA and ATTACH are refused.
- one statement: sqlite3's execute() refuses "SELECT 1; DROP TABLE ...".
- row limit: only the first rows are fetched, so a huge result is never built.
- size limits: SQLite refuses any value over MAX_VALUE_BYTES or a result over MAX_COLUMNS
  columns, and fetching stops once the rows add up to more than MAX_RESULT_BYTES.
- time limit: SQLite calls a progress handler while it works; it stops after the deadline.
"""

import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass

import pandas as pd

import db

# The authorizer actions a SELECT needs. Anything else is refused.
ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,  # the statement itself
    sqlite3.SQLITE_READ,  # reading a column
    sqlite3.SQLITE_FUNCTION,  # calling a function, e.g. COUNT or ROUND
    sqlite3.SQLITE_RECURSIVE,  # WITH RECURSIVE
}
# How often SQLite calls the progress handler, in virtual machine steps.
PROGRESS_CHECK_EVERY = 1000
# Memory limits, so one query can't fill the server's memory (e.g. SELECT zeroblob(10^9)).
MAX_VALUE_BYTES = 100_000
MAX_COLUMNS = 100
MAX_RESULT_BYTES = 20_000_000


def unique_column_names(names: list[str]) -> list[str]:
    """['id', 'day', 'id'] -> ['id', 'day', 'id_2']. A join like SELECT * FROM a JOIN b
    repeats column names, and the result table can't show two columns with one name."""
    unique_names = []
    for name in names:
        new_name, copy_number = name, 2
        while new_name in unique_names:
            new_name, copy_number = f"{name}_{copy_number}", copy_number + 1
        unique_names.append(new_name)
    return unique_names


class QueryRejected(Exception):
    """The query broke a rule or failed. The message is shown to the visitor."""


@dataclass(frozen=True)
class QueryResult:
    rows: pd.DataFrame
    has_more_rows: bool  # True if rows were cut off at the row limit
    seconds: float


class SafeQueryRunner:
    """Runs one visitor query at a time, inside the limits given here."""

    def __init__(self, max_rows: int = 1000, time_limit_seconds: float = 5.0):
        self.max_rows = max_rows
        self.time_limit_seconds = time_limit_seconds

    def run(self, sql: str) -> QueryResult:
        # A fresh connection per query, so the limits never touch the app's shared one.
        with closing(db.connect_read_only()) as conn:
            conn.set_authorizer(self.allow_only_reading)
            started = time.monotonic()
            deadline = started + self.time_limit_seconds
            conn.set_progress_handler(lambda: time.monotonic() > deadline, PROGRESS_CHECK_EVERY)
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
            conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, MAX_COLUMNS)
            try:
                cursor = conn.execute(sql)
                if cursor.description is None:  # e.g. only a comment
                    raise QueryRejected("The query returned no table. Write a SELECT.")
                rows = self.fetch_within_limits(cursor)
            except sqlite3.Error as error:
                raise QueryRejected(self.explain(error)) from error
            columns = unique_column_names([column[0] for column in cursor.description])
            seconds = time.monotonic() - started

        return QueryResult(
            rows=pd.DataFrame(rows[: self.max_rows], columns=columns),
            has_more_rows=len(rows) > self.max_rows,
            seconds=seconds,
        )

    def fetch_within_limits(self, cursor: sqlite3.Cursor) -> list[tuple]:
        """Up to max_rows + 1 rows (the extra one shows whether there were more),
        refusing the result if it grows past MAX_RESULT_BYTES."""
        rows, result_bytes = [], 0
        for row in cursor:
            rows.append(row)
            result_bytes += sum(len(value) if isinstance(value, (str, bytes)) else 8 for value in row)
            if result_bytes > MAX_RESULT_BYTES:
                raise QueryRejected("The result is too large to show. Select fewer or smaller columns.")
            if len(rows) > self.max_rows:
                break
        return rows

    @staticmethod
    def allow_only_reading(action: int, *details) -> int:
        """SQLite's authorizer callback: called for every action while the query is compiled.
        `details` (table, column, database, trigger) aren't needed: only the action matters."""
        return sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY

    def explain(self, error: sqlite3.Error) -> str:
        """SQLite's error, reworded where the raw message would be unclear."""
        message = str(error)
        if message in ("not authorized", "authorization denied"):  # the authorizer said no
            return "Only SELECT queries can run here (no writes, PRAGMA or ATTACH)."
        if message == "interrupted":  # the progress handler hit the deadline
            return f"Stopped: the query took longer than {self.time_limit_seconds:g} seconds."
        if message == "string or blob too big":  # a value over MAX_VALUE_BYTES
            return f"A value in the result is too large (limit {MAX_VALUE_BYTES:,} bytes)."
        if "one statement at a time" in message:
            return "Run one statement at a time (only one ; at the end)."
        return message  # syntax errors, unknown columns...: SQLite's message is clear
