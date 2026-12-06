"""db.py: the connection settings and the read-only connection the app uses."""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import db
from helpers import count_rows

WRITES = [
    pytest.param("INSERT INTO participants VALUES (9999, 25, 'F')", id="insert"),
    pytest.param("UPDATE participants SET age = 99", id="update"),
    pytest.param("DELETE FROM participants", id="delete"),
    pytest.param("DROP TABLE physical_rt", id="drop table"),
    pytest.param("CREATE TABLE notes (text TEXT)", id="create table"),
]


def test_tests_use_a_temporary_database(test_db_path: Path):
    assert db.DB_PATH == test_db_path
    assert db.DB_PATH != db.PROJECT_DIR / "data" / "app.db"


def test_init_db_creates_tables_and_views(empty_db: sqlite3.Connection):
    names = {
        name
        for (name,) in empty_db.execute(
            "SELECT name FROM sqlite_schema WHERE type IN ('table', 'view')"
        )
    }
    assert names == {
        "participants",
        "daily_logs",
        "physical_rt",
        "cognitive_rt",
        "sleep_per_night",
        "reaction_time_per_morning",
    }


def test_writing_connection_turns_foreign_keys_on(empty_db: sqlite3.Connection):
    assert empty_db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_read_only_connection_can_read(read_only_conn: sqlite3.Connection):
    assert count_rows(read_only_conn, "participants") > 0


@pytest.mark.parametrize("sql", WRITES)
def test_read_only_connection_rejects_writes(read_only_conn: sqlite3.Connection, sql: str):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        read_only_conn.execute(sql)


def test_read_only_connection_needs_an_existing_file():
    # The autouse test_db_path fixture points at a file that was never created.
    with pytest.raises(FileNotFoundError):
        db.connect_read_only()
    assert not db.DB_PATH.exists()  # and it did not create one


def test_query_returns_dataframe_and_uses_params(read_only_conn: sqlite3.Connection):
    result = db.query(read_only_conn, "SELECT id, age FROM participants WHERE id = ?", (7,))
    assert isinstance(result, pd.DataFrame)
    assert list(result.columns) == ["id", "age"]
    assert result["id"].tolist() == [7]
