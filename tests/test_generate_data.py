"""generate_data.py: same data on every run, and every row fits schema.sql."""

import sqlite3
from collections import Counter

import generate_data
from generate_data import StudyData
from helpers import count_rows, insert_row


def morning_key(row: tuple) -> tuple[int, int]:
    """(participant_id, day): the first two columns of every per-morning row."""
    return row[0], row[1]


def test_same_seed_gives_same_data(study_data: StudyData):
    assert generate_data.generate() == study_data


def test_participant_ids_are_1_to_n(study_data: StudyData):
    ids = [participant_id for participant_id, _age, _sex in study_data.participants]
    assert ids == list(range(1, generate_data.N_PARTICIPANTS + 1))


def test_at_most_one_log_per_participant_per_day(study_data: StudyData):
    logged_mornings = [morning_key(row) for row in study_data.daily_logs]
    assert len(logged_mornings) == len(set(logged_mornings))


def test_every_test_has_all_its_trials(study_data: StudyData):
    physical_trials = Counter(morning_key(row) for row in study_data.physical_rt)
    cognitive_trials = Counter(morning_key(row) for row in study_data.cognitive_rt)
    assert set(physical_trials.values()) == {generate_data.N_PHYSICAL_TRIALS}
    assert set(cognitive_trials.values()) == {generate_data.N_COGNITIVE_TRIALS}


def test_data_has_planned_missing_values(study_data: StudyData):
    """The generator plants missing data, so the analysis has some to handle."""
    n_expected_mornings = generate_data.N_PARTICIPANTS * generate_data.N_DAYS
    assert len(study_data.daily_logs) < n_expected_mornings  # skipped mornings
    assert any(row[4] is None for row in study_data.daily_logs)  # skipped sleep_quality
    assert any(row[3] is None for row in study_data.physical_rt)  # missed press
    assert any(row[6] is None for row in study_data.cognitive_rt)  # timed out


def test_all_rows_are_saved(read_only_conn: sqlite3.Connection, study_data: StudyData):
    # filled_db_path saves study_data, so reaching here means schema.sql accepted every row.
    for table in generate_data.TABLES_CHILDREN_FIRST:
        assert count_rows(read_only_conn, table) == len(getattr(study_data, table)), table


def test_recreate_tables_empties_the_database(empty_db: sqlite3.Connection):
    insert_row(empty_db, "participants", {"id": 1, "age": 25, "sex": "F"})
    empty_db.commit()

    generate_data.recreate_tables()

    assert count_rows(empty_db, "participants") == 0
