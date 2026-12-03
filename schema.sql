-- Database structure. Define your tables and indexes here,
-- then run:  uv run python db.py
-- (it creates data/app.db and applies this file).

-- One row per person. id = anonymous participant code.
CREATE TABLE IF NOT EXISTS participants (
    id   INTEGER PRIMARY KEY,
    age  INTEGER NOT NULL,
    sex  TEXT    NOT NULL CHECK (sex IN ('F', 'M', 'NB'))
);

-- One row per person per morning. Sleep times required, questions optional.
CREATE TABLE IF NOT EXISTS daily_logs (
    participant_id INTEGER NOT NULL REFERENCES participants(id),
    day            INTEGER NOT NULL CHECK (day BETWEEN 1 AND 14),
    fell_asleep    TEXT    NOT NULL,   -- 'YYYY-MM-DD HH:MM'
    woke_up        TEXT    NOT NULL,
    sleep_quality  INTEGER CHECK (sleep_quality BETWEEN 1 AND 10),  -- NULL = not answered
    mood           INTEGER CHECK (mood BETWEEN 1 AND 10),           -- NULL = not answered
    PRIMARY KEY (participant_id, day)
);

-- 5 rows per morning: press when the dot appears.
CREATE TABLE IF NOT EXISTS physical_rt (
    participant_id INTEGER NOT NULL,
    day            INTEGER NOT NULL,
    trial_number   INTEGER NOT NULL CHECK (trial_number BETWEEN 1 AND 5),
    rt_ms          INTEGER,            -- NULL = no response
    PRIMARY KEY (participant_id, day, trial_number),
    FOREIGN KEY (participant_id, day) REFERENCES daily_logs(participant_id, day)
);

-- 3 rows per morning: arithmetic under time pressure.
CREATE TABLE IF NOT EXISTS cognitive_rt (
    participant_id INTEGER NOT NULL,
    day            INTEGER NOT NULL,
    trial_number   INTEGER NOT NULL CHECK (trial_number BETWEEN 1 AND 3),
    problem        TEXT    NOT NULL,   -- e.g. '17 + 26'
    correct_answer INTEGER NOT NULL,
    given_answer   INTEGER,            -- NULL = no answer
    rt_ms          INTEGER,            -- NULL = timed out
    PRIMARY KEY (participant_id, day, trial_number),
    FOREIGN KEY (participant_id, day) REFERENCES daily_logs(participant_id, day)
);
