"""queries/*.sql: every file runs, and each analysis returns the expected shape.

The data is the full simulated study (fixed seed), so the effects planted in
generate_data.py must show up in the results.
"""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import db
import generate_data
from helpers import count_rows

QUERIES_DIR = db.PROJECT_DIR / "queries"
QUERY_FILES = sorted(QUERIES_DIR.glob("*.sql"))

# Queries with ? placeholders, and the values to run them with in the tests.
QUERY_PARAMS = {
    "participant_nights": (1,),
    "participant_summary": (1,),
}


def run_query_file(conn: sqlite3.Connection, name: str) -> pd.DataFrame:
    sql = (QUERIES_DIR / f"{name}.sql").read_text(encoding="utf-8")
    return db.query(conn, sql, QUERY_PARAMS.get(name, ()))


@pytest.mark.parametrize("query_file", QUERY_FILES, ids=lambda path: path.stem)
def test_query_file_runs_and_returns_rows(read_only_conn: sqlite3.Connection, query_file: Path):
    assert not run_query_file(read_only_conn, query_file.stem).empty


def test_missing_data_report(read_only_conn: sqlite3.Connection):
    report = run_query_file(read_only_conn, "missing_data_report")
    n_participants = generate_data.N_PARTICIPANTS

    assert report["day"].tolist() == list(range(1, generate_data.N_DAYS + 1))
    assert report["logged"].sum() == count_rows(read_only_conn, "daily_logs")
    # Every expected morning is logged or missing, and missing is skipped or dropped out.
    assert (report["logged"] + report["missing"] == n_participants).all()
    assert (report["skipped"] + report["dropped_out"] == report["missing"]).all()
    assert (report["still_active"] == n_participants - report["dropped_out"]).all()
    # Once dropped out, always dropped out.
    assert report["dropped_out"].is_monotonic_increasing
    # On the last day a skip can't be told apart from a dropout.
    assert report["skipped"].iloc[-1] == 0


def test_late_sleepers_sleep_quality(read_only_conn: sqlite3.Connection):
    result = run_query_file(read_only_conn, "late_sleepers_sleep_quality")
    bedtime_columns = ["before_midnight", "midnight_to_1am", "one_to_2am", "after_2am"]
    answered_nights = read_only_conn.execute(
        "SELECT COUNT(*) FROM daily_logs WHERE sleep_quality IS NOT NULL"
    ).fetchone()[0]

    assert list(result.columns) == ["sleep_duration_group", "nights", *bedtime_columns]
    assert result["sleep_duration_group"].is_monotonic_increasing
    assert result["nights"].sum() == answered_nights
    assert result[bedtime_columns].stack().between(1, 10).all()
    # Planted effect: at the same sleep duration, later to bed -> lower quality.
    assert (result["before_midnight"] > result["after_2am"]).all()


def test_within_person_sleep_vs_reaction_time(read_only_conn: sqlite3.Connection):
    result = run_query_file(read_only_conn, "within_person_sleep_vs_reaction_time")

    assert len(result) == 5
    assert result["sleep_vs_usual_group"].is_monotonic_increasing
    assert result["mornings"].sum() == count_rows(read_only_conn, "reaction_time_per_morning")
    # Groups go from least to most sleep, so the average sleep difference rises...
    assert result["avg_sleep_vs_usual_hours"].is_monotonic_increasing
    # ...and (planted effect) reaction time falls: less sleep, slower reactions.
    assert result["avg_rt_vs_usual_ms"].is_monotonic_decreasing


def test_rolling_sleep_debt_vs_reaction_time(read_only_conn: sqlite3.Connection):
    result = run_query_file(read_only_conn, "rolling_sleep_debt_vs_reaction_time")

    assert set(result["predictor"]) == {"last night only", "last 3 nights summed"}
    # Both predictors are computed on the same mornings, so they are comparable.
    assert result["mornings"].nunique() == 1
    assert result["correlation_with_rt"].between(-1, 1).all()
    # Planted effect: more sleep debt goes with slower reactions.
    assert (result["correlation_with_rt"] > 0).all()
    assert result["correlation_with_rt"].is_monotonic_decreasing  # ORDER BY ... DESC
