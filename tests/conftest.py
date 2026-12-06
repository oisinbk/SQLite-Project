"""Shared fixtures. Every test runs on a temporary database, never on data/app.db."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

import db
import generate_data


@pytest.fixture(autouse=True)
def test_db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point db.py at a database file in a fresh temporary folder.
    autouse: applied to every test, so no test can reach the real data/app.db."""
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


@pytest.fixture
def empty_db(test_db_path: Path) -> Iterator[sqlite3.Connection]:
    """A writing connection to a database with the schema but no rows."""
    db.init_db()
    conn = db.connect()
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def study_data() -> generate_data.StudyData:
    """The full simulated study. Generated once, shared by all tests."""
    return generate_data.generate()


@pytest.fixture(scope="session")
def filled_db_path(
    tmp_path_factory: pytest.TempPathFactory, study_data: generate_data.StudyData
) -> Path:
    """A temporary database filled the same way generate_data.py fills data/app.db.
    Built once per test run: saving all rows takes a few seconds."""
    path = tmp_path_factory.mktemp("filled") / "study.db"
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(db, "DB_PATH", path)
        generate_data.recreate_tables()
        generate_data.save(study_data)
    return path


@pytest.fixture
def read_only_conn(
    filled_db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[sqlite3.Connection]:
    """A read-only connection to the filled database, like the app uses."""
    monkeypatch.setattr(db, "DB_PATH", filled_db_path)
    conn = db.connect_read_only()
    yield conn
    conn.close()
