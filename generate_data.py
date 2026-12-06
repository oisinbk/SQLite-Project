"""Generate a SIMULATED sleep study and load it into data/app.db.

1000 students, 14 mornings (Sun 2026-06-28 to Sat 2026-07-11, end of HUJI
semester B into the exam period). Each morning: last night's sleep times,
sleep quality and mood (1-10), then 5 physical RT trials (phone button turns
red -> press) and 3 arithmetic problems.

All data is fake. The effects below are planted on purpose so the analysis can
check it finds them again ("parameter recovery").

Note: the order of the random draws decides the data. Moving a random.* call
(even into another function) changes every value after it.

Run with:  uv run python generate_data.py
"""

import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import NamedTuple

import db

SEED = 42  # same seed -> same "random" data every run
N_PARTICIPANTS = 1000
N_DAYS = 14
START_DATE = date(2026, 6, 28)  # morning of day 1 (a Sunday)
EXAM_START_DAY = 8  # day 8 = Sun 2026-07-05, exams from here on
FREE_MORNINGS = {4, 5}  # weekday(): Friday=4, Saturday=5 -> no classes, sleep in
N_PHYSICAL_TRIALS = 5
N_COGNITIVE_TRIALS = 3

P_DAY_MISSING = 0.10
P_DROPOUT = 0.05
P_QUESTION_SKIPPED = 0.04
P_TEST_SKIPPED = 0.03
COGNITIVE_TIME_LIMIT_MS = 10_000
RESTED_SLEEP_HOURS = 7.5  # sleep debt = hours slept below this
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M"  # the format schema.sql checks for

# Tables to empty before a fresh run. Children first, because of the foreign keys.
TABLES_CHILDREN_FIRST = ["physical_rt", "cognitive_rt", "daily_logs", "participants"]


class SleeperType(NamedTuple):
    share: float  # share of participants of this type
    usual_bedtime: float  # hours after midnight (negative = the evening before)
    usual_sleep_hours: float


SLEEPER_TYPES = {
    "typical": SleeperType(0.77, 1.0, 6.25),  # asleep ~01:00, ~6.25 h
    "responsible": SleeperType(0.18, -1.0, 7.5),  # asleep ~23:00, ~7.5 h
    "chronic_short": SleeperType(0.05, 1.5, 4.75),  # asleep ~01:30, ~4.75 h
}


@dataclass(frozen=True)
class Participant:
    """One student. Only id, age and sex are stored; the rest are hidden traits
    used only to generate the data."""

    id: int
    age: int
    sex: str
    usual_bedtime: float  # hours after midnight
    usual_sleep_hours: float
    mood_baseline: float
    ability: float  # one "general ability" shared by BOTH tests
    physical_rt_baseline_ms: float  # phone button
    arithmetic_baseline_ms: float
    last_day: int  # N_DAYS, or earlier for a dropout

    def as_row(self) -> tuple:
        return (self.id, self.age, self.sex)


@dataclass(frozen=True)
class Night:
    """The sleep before one study morning."""

    fell_asleep: datetime
    woke_up: datetime
    hours_slept: float
    bedtime: float  # hours after midnight (negative = the evening before)
    is_exam_period: bool


@dataclass(frozen=True)
class ArithmeticProblem:
    text: str  # e.g. "7 + 5"
    answer: int
    time_multiplier: float  # how much longer than an average problem it takes
    difficulty: int  # 0 = easy, 1 = medium, 2 = hard


@dataclass
class StudyData:
    """All generated rows, one list per table, in the column order of schema.sql."""

    participants: list[tuple] = field(default_factory=list)
    daily_logs: list[tuple] = field(default_factory=list)
    physical_rt: list[tuple] = field(default_factory=list)
    cognitive_rt: list[tuple] = field(default_factory=list)


def clip(value: float, low: float, high: float) -> float:
    """Limit value to the range [low, high]."""
    return max(low, min(high, value))


def sleep_debt_hours(hours_slept: float) -> float:
    return max(0.0, RESTED_SLEEP_HOURS - hours_slept)


# --- Participants -------------------------------------------------------------


def make_participant(participant_id: int) -> Participant:
    sleeper_type = random.choices(
        list(SLEEPER_TYPES.values()),
        weights=[sleeper.share for sleeper in SLEEPER_TYPES.values()],
    )[0]
    ability = random.gauss(0, 1)
    # Keyword arguments are evaluated top to bottom, which fixes the draw order.
    return Participant(
        id=participant_id,
        age=round(clip(random.gauss(23.5, 2.5), 18, 30)),
        sex=random.choices(["F", "M", "NB"], weights=[48, 48, 4])[0],  # planted: NO effect
        usual_bedtime=sleeper_type.usual_bedtime + random.gauss(0, 0.5),
        usual_sleep_hours=sleeper_type.usual_sleep_hours + random.gauss(0, 0.4),
        mood_baseline=random.gauss(0, 0.8),
        ability=ability,
        physical_rt_baseline_ms=290 - 20 * ability + random.gauss(0, 10),
        arithmetic_baseline_ms=5400 * math.exp(-0.18 * ability + random.gauss(0, 0.08)),
        last_day=draw_last_day(),
    )


def draw_last_day() -> int:
    """5% drop out: their last day is somewhere between day 3 and 13."""
    if random.random() < P_DROPOUT:
        return random.randint(3, 13)
    return N_DAYS


# --- Sleep and the morning questions ------------------------------------------


def make_night(person: Participant, day: int, previous_hours_slept: float | None) -> Night:
    """The sleep before the morning of `day`."""
    morning = START_DATE + timedelta(days=day - 1)
    is_free_morning = morning.weekday() in FREE_MORNINGS
    is_exam_period = day >= EXAM_START_DAY

    bedtime = person.usual_bedtime + random.gauss(0, 0.6)
    hours_slept = person.usual_sleep_hours + random.gauss(0, 0.7)
    if is_free_morning:  # Thu->Fri and Fri->Sat nights: later to bed, sleep in
        bedtime += 1.0
        hours_slept += 1.5
    if is_exam_period:  # exam period: later and shorter
        bedtime += 0.5
        hours_slept -= 0.5
    had_short_night = (
        previous_hours_slept is not None
        and previous_hours_slept < person.usual_sleep_hours - 1.5
    )
    if had_short_night:  # catch-up after a short night
        hours_slept += 0.5 * (person.usual_sleep_hours - previous_hours_slept)

    unusual_night_draw = random.random()
    if unusual_night_draw < (0.04 if is_exam_period else 0.02):  # all-nighter
        bedtime += 2.0
        hours_slept = random.uniform(1.0, 3.0)
    elif (
        previous_hours_slept is not None
        and previous_hours_slept < 4
        and unusual_night_draw < 0.35
    ) or unusual_night_draw < 0.03:  # crash sleep
        hours_slept = random.uniform(10, 12)

    # schema allows 1-14 h; keep a margin for rounding to minutes
    hours_slept = clip(hours_slept, 1.05, 12.5)
    midnight = datetime.combine(morning, datetime.min.time())
    fell_asleep = midnight + timedelta(hours=bedtime)  # negative -> evening before
    woke_up = fell_asleep + timedelta(hours=hours_slept)
    return Night(fell_asleep, woke_up, hours_slept, bedtime, is_exam_period)


def rating_or_none(value: float) -> int | None:
    """Clip to the 1-10 scale; sometimes the question is skipped (NULL)."""
    if random.random() < P_QUESTION_SKIPPED:
        return None
    return round(clip(value, 1, 10))


def daily_log_row(person: Participant, day: int, night: Night) -> tuple:
    hours_after_midnight = max(night.bedtime, 0)  # same hours but later -> worse quality
    quality = (
        5.5
        + 0.9 * (night.hours_slept - 6.5)
        - 0.4 * hours_after_midnight
        + random.gauss(0, 0.8)
    )
    # mood follows quality but with LOUDER noise than quality has
    mood = (
        5.5
        + person.mood_baseline
        + 0.6 * (quality - 5.5)
        - 0.7 * night.is_exam_period
        + random.gauss(0, 1.6)
    )
    return (
        person.id,
        day,
        night.fell_asleep.strftime(TIMESTAMP_FORMAT),
        night.woke_up.strftime(TIMESTAMP_FORMAT),
        rating_or_none(quality),
        rating_or_none(mood),
    )


# --- Reaction time tests -------------------------------------------------------


def physical_reaction_time(person: Participant, sleep_debt: float) -> int | None:
    """One button press in ms (None = missed). Slower, more lapses with sleep debt."""
    outcome = random.random()
    if outcome < 0.01:
        return None  # missed press
    if outcome < 0.03:
        return round(random.uniform(60, 119))  # pressed before it turned red (guess)
    reaction_time = (
        person.physical_rt_baseline_ms + 18 * sleep_debt
    ) * random.lognormvariate(0, 0.12)
    if random.random() < 0.02 + 0.03 * sleep_debt:  # lapse: much slower press
        reaction_time += random.uniform(200, 600)
    return round(reaction_time)


def physical_trials(person: Participant, day: int, sleep_debt: float) -> list[tuple]:
    return [
        (person.id, day, trial_number, physical_reaction_time(person, sleep_debt))
        for trial_number in range(1, N_PHYSICAL_TRIALS + 1)
    ]


def make_problem() -> ArithmeticProblem:
    level = random.choices(["easy", "medium", "hard"], weights=[40, 30, 30])[0]
    if level == "easy":
        a, b = random.randint(2, 9), random.randint(2, 9)
        return ArithmeticProblem(f"{a} + {b}", a + b, 0.6, 0)
    if level == "medium":
        a, b = random.randint(3, 9), random.randint(3, 9)
        return ArithmeticProblem(f"{a} × {b}", a * b, 0.9, 1)
    a, b = random.randint(12, 89), random.randint(12, 89)
    return ArithmeticProblem(f"{a} + {b}", a + b, 1.5, 2)


def cognitive_trial_row(
    person: Participant, day: int, trial_number: int, sleep_debt: float
) -> tuple:
    """One arithmetic problem. Practice makes it faster over the days;
    tiredness mostly costs accuracy."""
    problem = make_problem()
    practice = 1 - 0.012 * (day - 1)  # ~15% faster by day 14
    reaction_time = (
        person.arithmetic_baseline_ms
        * problem.time_multiplier
        * (1 + 0.04 * sleep_debt)
        * practice
        * random.lognormvariate(0, 0.35)
    )
    if reaction_time > COGNITIVE_TIME_LIMIT_MS:  # timed out: no answer, no time
        return (person.id, day, trial_number, problem.text, problem.answer, None, None)

    p_error = clip(
        0.03 + 0.04 * problem.difficulty + 0.03 * sleep_debt - 0.02 * person.ability,
        0.01,
        0.6,
    )
    given_answer = problem.answer
    if random.random() < p_error:
        given_answer = problem.answer + random.choice([-1, 1]) * random.randint(1, 10)
    return (
        person.id,
        day,
        trial_number,
        problem.text,
        problem.answer,
        given_answer,
        round(reaction_time),
    )


def cognitive_trials(person: Participant, day: int, sleep_debt: float) -> list[tuple]:
    return [
        cognitive_trial_row(person, day, trial_number, sleep_debt)
        for trial_number in range(1, N_COGNITIVE_TRIALS + 1)
    ]


# --- The whole study ----------------------------------------------------------


def simulate_mornings(person: Participant, data: StudyData) -> None:
    """Add one participant's mornings (log + tests) to `data`."""
    previous_hours_slept = None
    for day in range(1, person.last_day + 1):
        night = make_night(person, day, previous_hours_slept)
        previous_hours_slept = night.hours_slept
        if random.random() < P_DAY_MISSING:
            continue  # missed the whole morning: no log, no tests

        data.daily_logs.append(daily_log_row(person, day, night))
        sleep_debt = sleep_debt_hours(night.hours_slept)
        if random.random() >= P_TEST_SKIPPED:
            data.physical_rt += physical_trials(person, day, sleep_debt)
        if random.random() >= P_TEST_SKIPPED:
            data.cognitive_rt += cognitive_trials(person, day, sleep_debt)


def generate() -> StudyData:
    random.seed(SEED)
    data = StudyData()
    for participant_id in range(1, N_PARTICIPANTS + 1):
        person = make_participant(participant_id)
        data.participants.append(person.as_row())
        simulate_mornings(person, data)
    return data


# --- Saving -------------------------------------------------------------------


def recreate_tables() -> None:
    """Drop the views and tables and create them again from schema.sql.
    (CREATE ... IF NOT EXISTS would skip ones that already exist,
    so schema.sql changes would not be applied.)
    A table's indexes are dropped together with the table."""
    with db.connect() as conn:
        views = conn.execute("SELECT name FROM sqlite_schema WHERE type = 'view'").fetchall()
        for (view,) in views:
            conn.execute(f"DROP VIEW {view}")
        for table in TABLES_CHILDREN_FIRST:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    db.init_db()


def save(data: StudyData) -> None:
    with db.connect() as conn:  # one transaction: all or nothing
        conn.executemany("INSERT INTO participants VALUES (?, ?, ?)", data.participants)
        conn.executemany("INSERT INTO daily_logs VALUES (?, ?, ?, ?, ?, ?)", data.daily_logs)
        conn.executemany("INSERT INTO physical_rt VALUES (?, ?, ?, ?)", data.physical_rt)
        conn.executemany(
            "INSERT INTO cognitive_rt VALUES (?, ?, ?, ?, ?, ?, ?)", data.cognitive_rt
        )


def main() -> None:
    data = generate()
    recreate_tables()
    save(data)
    print(
        f"Inserted {len(data.participants)} participants, {len(data.daily_logs)} daily logs, "
        f"{len(data.physical_rt)} physical RT trials, "
        f"{len(data.cognitive_rt)} cognitive RT trials."
    )


if __name__ == "__main__":
    main()
