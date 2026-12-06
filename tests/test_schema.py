"""schema.sql rejects bad rows: CHECK constraints, STRICT types and foreign keys.

Each bad row is a valid row with ONE value changed, so the test shows that this
one value is what the database rejects. To test a new rule, add a line to BAD_ROWS.
"""

import sqlite3

import pytest

from helpers import count_rows, insert_row

# The morning every test starts with (see db_with_one_morning).
PARTICIPANT_1 = {"id": 1, "age": 25, "sex": "F"}
DAY_1_LOG = {
    "participant_id": 1,
    "day": 1,  # study day 1 = morning of 2026-06-28
    "fell_asleep": "2026-06-27 23:30",
    "woke_up": "2026-06-28 07:00",
    "sleep_quality": 7,
    "mood": 6,
}

# Valid new rows that fit next to that morning. The bad rows are built from these.
VALID_ROWS = {
    "participants": {"id": 2, "age": 30, "sex": "M"},
    "daily_logs": {
        "participant_id": 1,
        "day": 2,
        "fell_asleep": "2026-06-28 23:30",
        "woke_up": "2026-06-29 07:00",
        "sleep_quality": 7,
        "mood": 6,
    },
    "physical_rt": {"participant_id": 1, "day": 1, "trial_number": 1, "rt_ms": 250},
    "cognitive_rt": {
        "participant_id": 1,
        "day": 1,
        "trial_number": 1,
        "problem": "7 + 5",
        "correct_answer": 12,
        "given_answer": 12,
        "rt_ms": 3000,
    },
}


def bad_row(table: str, reason: str, **changes) -> pytest.param:
    """A valid row of `table` with `changes` applied; `reason` is the test id."""
    return pytest.param(table, {**VALID_ROWS[table], **changes}, id=reason)


BAD_ROWS = [
    # participants
    bad_row("participants", "age under 18", age=17),
    bad_row("participants", "age over 100", age=101),
    bad_row("participants", "unknown sex", sex="X"),
    bad_row("participants", "missing age", age=None),
    bad_row("participants", "STRICT: text age", age="twenty"),
    # daily_logs
    bad_row("daily_logs", "day 0", day=0),
    bad_row("daily_logs", "day 15", day=15),
    bad_row("daily_logs", "missing fell_asleep", fell_asleep=None),
    bad_row("daily_logs", "timestamp with seconds", fell_asleep="2026-06-28 23:30:00"),
    bad_row("daily_logs", "timestamp in wrong format", fell_asleep="28/06/2026 23:30"),
    bad_row("daily_logs", "impossible hour", fell_asleep="2026-06-28 25:00"),
    bad_row("daily_logs", "woke before falling asleep", fell_asleep="2026-06-29 08:00"),
    bad_row("daily_logs", "under 1 hour of sleep", woke_up="2026-06-29 00:15"),
    bad_row("daily_logs", "over 14 hours of sleep", fell_asleep="2026-06-28 16:00"),
    bad_row("daily_logs", "day does not match wake-up date", day=3),
    bad_row("daily_logs", "sleep quality 0", sleep_quality=0),
    bad_row("daily_logs", "mood 11", mood=11),
    bad_row("daily_logs", "STRICT: fractional rating", sleep_quality=7.5),
    bad_row("daily_logs", "unknown participant", participant_id=99),
    # physical_rt
    bad_row("physical_rt", "trial 6", trial_number=6),
    bad_row("physical_rt", "rt 0 ms", rt_ms=0),
    bad_row("physical_rt", "rt over 2000 ms", rt_ms=2001),
    bad_row("physical_rt", "STRICT: text rt", rt_ms="fast"),
    bad_row("physical_rt", "physical: no daily log for that morning", day=2),
    # cognitive_rt
    bad_row("cognitive_rt", "trial 4", trial_number=4),
    bad_row("cognitive_rt", "rt over 10 s", rt_ms=10_001),
    bad_row("cognitive_rt", "answer without a time", rt_ms=None),
    bad_row("cognitive_rt", "time without an answer", given_answer=None),
    bad_row("cognitive_rt", "missing problem", problem=None),
    bad_row("cognitive_rt", "cognitive: no daily log for that morning", day=2),
]


@pytest.fixture
def db_with_one_morning(empty_db: sqlite3.Connection) -> sqlite3.Connection:
    """participant 1 with a daily log for day 1 (no test trials yet)."""
    insert_row(empty_db, "participants", PARTICIPANT_1)
    insert_row(empty_db, "daily_logs", DAY_1_LOG)
    return empty_db


@pytest.mark.parametrize("table", VALID_ROWS)
def test_valid_row_is_accepted(db_with_one_morning: sqlite3.Connection, table: str):
    # Makes sure each bad row below fails because of its ONE change.
    insert_row(db_with_one_morning, table, VALID_ROWS[table])


@pytest.mark.parametrize("table, row", BAD_ROWS)
def test_bad_row_is_rejected(db_with_one_morning: sqlite3.Connection, table: str, row: dict):
    with pytest.raises(sqlite3.IntegrityError):
        insert_row(db_with_one_morning, table, row)


def test_morning_cannot_be_logged_twice(db_with_one_morning: sqlite3.Connection):
    with pytest.raises(sqlite3.IntegrityError):
        insert_row(db_with_one_morning, "daily_logs", DAY_1_LOG)


def test_deleting_participant_deletes_all_their_data(db_with_one_morning: sqlite3.Connection):
    conn = db_with_one_morning
    insert_row(conn, "physical_rt", VALID_ROWS["physical_rt"])
    insert_row(conn, "cognitive_rt", VALID_ROWS["cognitive_rt"])

    conn.execute("DELETE FROM participants WHERE id = 1")

    for table in VALID_ROWS:
        assert count_rows(conn, table) == 0, table
