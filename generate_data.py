"""Generate a SIMULATED sleep study and load it into data/app.db.

1000 students, 14 mornings (Sun 2026-06-28 to Sat 2026-07-11, end of HUJI
semester B into the exam period). Each morning: last night's sleep times,
sleep quality and mood (1-10), then 5 physical RT trials (phone button turns
red -> press) and 3 arithmetic problems.

All data is fake. The effects below are planted on purpose so the analysis can
check it finds them again ("parameter recovery").

Run with:  uv run python generate_data.py
"""

import math
import random
from datetime import date, datetime, timedelta

import db

SEED = 42  # same seed -> same "random" data every run
N_PARTICIPANTS = 1000
N_DAYS = 14
START = date(2026, 6, 28)  # morning of day 1 (a Sunday)
EXAM_START_DAY = 8  # day 8 = Sun 2026-07-05, exams from here on
FREE_MORNINGS = {4, 5}  # weekday(): Friday=4, Saturday=5 -> no classes, sleep in

# Sleeper types: (share of people, usual bedtime in hours after midnight, usual hours slept)
SLEEPER_TYPES = {
    "typical": (0.77, 1.0, 6.25),  # asleep ~01:00, ~6.25 h
    "responsible": (0.18, -1.0, 7.5),  # asleep ~23:00, ~7.5 h
    "chronic_short": (0.05, 1.5, 4.75),  # asleep ~01:30, ~4.75 h
}

P_DAY_MISSING = 0.10
P_DROPOUT = 0.05
P_QUESTION_SKIPPED = 0.04
P_TEST_SKIPPED = 0.03
COGNITIVE_TIME_LIMIT_MS = 10_000


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def make_person(pid):
    """One participant: stored facts (age, sex) + hidden traits used only to generate data."""
    kind = random.choices(list(SLEEPER_TYPES), weights=[t[0] for t in SLEEPER_TYPES.values()])[0]
    _, bed, dur = SLEEPER_TYPES[kind]
    ability = random.gauss(0, 1)  # one "general ability" shared by BOTH tests
    return {
        "id": pid,
        "age": round(clip(random.gauss(23.5, 2.5), 18, 30)),
        "sex": random.choices(["F", "M", "NB"], weights=[48, 48, 4])[0],  # planted: NO effect
        "bed": bed + random.gauss(0, 0.5),  # this person's usual bedtime
        "dur": dur + random.gauss(0, 0.4),  # this person's usual hours of sleep
        "mood_base": random.gauss(0, 0.8),
        "rt_base": 290 - 20 * ability + random.gauss(0, 10),  # ms, phone button
        "arith_base": 5400 * math.exp(-0.18 * ability + random.gauss(0, 0.08)),  # ms
        "ability": ability,
        # 5% drop out: their last day is somewhere between day 3 and 13
        "last_day": random.randint(3, 13) if random.random() < P_DROPOUT else N_DAYS,
    }


def make_night(p, day, prev_dur):
    """Sleep before the morning of `day`. Returns (fell_asleep, woke_up, hours)."""
    morning = START + timedelta(days=day - 1)
    free = morning.weekday() in FREE_MORNINGS
    exam = day >= EXAM_START_DAY

    bed = p["bed"] + random.gauss(0, 0.6)
    dur = p["dur"] + random.gauss(0, 0.7)
    if free:  # Thu->Fri and Fri->Sat nights: later to bed, sleep in
        bed += 1.0
        dur += 1.5
    if exam:  # exam period: later and shorter
        bed += 0.5
        dur -= 0.5
    if prev_dur is not None and prev_dur < p["dur"] - 1.5:  # catch-up after a short night
        dur += 0.5 * (p["dur"] - prev_dur)

    r = random.random()
    if r < (0.04 if exam else 0.02):  # all-nighter
        bed += 2.0
        dur = random.uniform(1.0, 3.0)
    elif (prev_dur is not None and prev_dur < 4 and r < 0.35) or r < 0.03:  # crash sleep
        dur = random.uniform(10, 12)

    dur = clip(dur, 1.05, 12.5)  # schema allows 1-14 h; margin for rounding to minutes
    midnight = datetime.combine(morning, datetime.min.time())
    fell = midnight + timedelta(hours=bed)  # negative bed -> evening of the day before
    woke = fell + timedelta(hours=dur)
    return fell, woke, dur, bed, exam


def rating_or_none(value):
    """Clip to the 1-10 scale; sometimes the question is skipped (NULL)."""
    if random.random() < P_QUESTION_SKIPPED:
        return None
    return round(clip(value, 1, 10))


def physical_trials(p, day, debt):
    """5 presses. Slower and more lapses with sleep debt (hours under 7.5)."""
    rows = []
    for t in range(1, 6):
        r = random.random()
        if r < 0.01:
            rt = None  # missed press
        elif r < 0.03:
            rt = round(random.uniform(60, 119))  # pressed before it turned red (guess)
        else:
            rt = (p["rt_base"] + 18 * debt) * random.lognormvariate(0, 0.12)
            if random.random() < 0.02 + 0.03 * debt:  # lapse: much slower press
                rt += random.uniform(200, 600)
            rt = round(rt)
        rows.append((p["id"], day, t, rt))
    return rows


def make_problem():
    """Returns (problem text, correct answer, time multiplier, difficulty 0-2)."""
    kind = random.choices(["easy", "medium", "hard"], weights=[40, 30, 30])[0]
    if kind == "easy":
        a, b = random.randint(2, 9), random.randint(2, 9)
        return f"{a} + {b}", a + b, 0.6, 0
    if kind == "medium":
        a, b = random.randint(3, 9), random.randint(3, 9)
        return f"{a} × {b}", a * b, 0.9, 1
    a, b = random.randint(12, 89), random.randint(12, 89)
    return f"{a} + {b}", a + b, 1.5, 2


def cognitive_trials(p, day, debt):
    """3 problems. Practice makes them faster over days; tiredness mostly costs accuracy."""
    rows = []
    practice = 1 - 0.012 * (day - 1)  # ~15% faster by day 14
    for t in range(1, 4):
        problem, correct, mult, difficulty = make_problem()
        rt = p["arith_base"] * mult * (1 + 0.04 * debt) * practice * random.lognormvariate(0, 0.35)
        if rt > COGNITIVE_TIME_LIMIT_MS:
            rows.append((p["id"], day, t, problem, correct, None, None))  # timed out
            continue
        p_error = clip(0.03 + 0.04 * difficulty + 0.03 * debt - 0.02 * p["ability"], 0.01, 0.6)
        given = correct
        if random.random() < p_error:
            given = correct + random.choice([-1, 1]) * random.randint(1, 10)
        rows.append((p["id"], day, t, problem, correct, given, round(rt)))
    return rows


def generate():
    random.seed(SEED)
    participants, logs, physical, cognitive = [], [], [], []

    for pid in range(1, N_PARTICIPANTS + 1):
        p = make_person(pid)
        participants.append((p["id"], p["age"], p["sex"]))
        prev_dur = None
        for day in range(1, p["last_day"] + 1):
            fell, woke, dur, bed, exam = make_night(p, day, prev_dur)
            prev_dur = dur
            if random.random() < P_DAY_MISSING:
                continue  # missed the whole morning: no log, no tests

            late = max(bed, 0)  # hours after midnight; same hours but later -> worse quality
            quality = 5.5 + 0.9 * (dur - 6.5) - 0.4 * late + random.gauss(0, 0.8)
            # mood follows quality but with LOUDER noise than quality has
            mood = 5.5 + p["mood_base"] + 0.6 * (quality - 5.5) - 0.7 * exam + random.gauss(0, 1.6)
            logs.append(
                (
                    pid,
                    day,
                    fell.strftime("%Y-%m-%d %H:%M"),
                    woke.strftime("%Y-%m-%d %H:%M"),
                    rating_or_none(quality),
                    rating_or_none(mood),
                )
            )

            debt = max(0.0, 7.5 - dur)
            if random.random() >= P_TEST_SKIPPED:
                physical += physical_trials(p, day, debt)
            if random.random() >= P_TEST_SKIPPED:
                cognitive += cognitive_trials(p, day, debt)

    return participants, logs, physical, cognitive


def main():
    participants, logs, physical, cognitive = generate()
    # Start fresh each run: drop the tables so schema.sql changes are applied
    # (CREATE TABLE IF NOT EXISTS skips tables that already exist).
    # Children first, because of the foreign keys.
    with db.connect() as conn:
        for table in ["physical_rt", "cognitive_rt", "daily_logs", "participants"]:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
    db.init_db()
    with db.connect() as conn:  # one transaction: all or nothing
        conn.executemany("INSERT INTO participants VALUES (?, ?, ?)", participants)
        conn.executemany("INSERT INTO daily_logs VALUES (?, ?, ?, ?, ?, ?)", logs)
        conn.executemany("INSERT INTO physical_rt VALUES (?, ?, ?, ?)", physical)
        conn.executemany("INSERT INTO cognitive_rt VALUES (?, ?, ?, ?, ?, ?, ?)", cognitive)
    print(
        f"Inserted {len(participants)} participants, {len(logs)} daily logs, "
        f"{len(physical)} physical RT trials, {len(cognitive)} cognitive RT trials."
    )


if __name__ == "__main__":
    main()
