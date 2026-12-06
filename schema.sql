-- Database structure. Define your tables, indexes and views here,
-- then run:  uv run python db.py
-- (it creates data/app.db and applies this file).
--
-- STRICT tables: SQLite really enforces the column types (no 'hello' in an INTEGER column).
-- ON DELETE CASCADE: deleting a participant (consent withdrawn) deletes all their data with them.

-- One row per person. id = anonymous participant code.
CREATE TABLE IF NOT EXISTS participants (
    id   INTEGER PRIMARY KEY,
    age  INTEGER NOT NULL CHECK (age BETWEEN 18 AND 100),   -- adults only (consent)
    sex  TEXT    NOT NULL CHECK (sex IN ('F', 'M', 'NB'))
) STRICT;

-- One row per person per morning. Sleep times required, questions optional.
-- Study day 1 = morning of 2026-06-28.
CREATE TABLE IF NOT EXISTS daily_logs (
    participant_id INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
    day            INTEGER NOT NULL CHECK (day BETWEEN 1 AND 14),
    -- 'YYYY-MM-DD HH:MM', a real date and time. strftime re-formats the value: the same
    -- string comes back only if it was valid (NULL for garbage, a different date for
    -- '2026-02-30'). IS, not =, so NULL gives FALSE instead of UNKNOWN (CHECK passes UNKNOWN).
    fell_asleep    TEXT    NOT NULL CHECK (fell_asleep IS strftime('%Y-%m-%d %H:%M', fell_asleep)),
    woke_up        TEXT    NOT NULL CHECK (woke_up     IS strftime('%Y-%m-%d %H:%M', woke_up)),
    sleep_quality  INTEGER CHECK (sleep_quality BETWEEN 1 AND 10),  -- NULL = not answered
    mood           INTEGER CHECK (mood BETWEEN 1 AND 10),           -- NULL = not answered
    PRIMARY KEY (participant_id, day),
    -- woke up after falling asleep, 1 to 14 hours later
    CHECK ((julianday(woke_up) - julianday(fell_asleep)) * 24 BETWEEN 1 AND 14),
    -- `day` and the wake-up date must agree
    CHECK (date(woke_up) = date('2026-06-28', '+' || (day - 1) || ' days'))
) STRICT;

-- 5 rows per morning: press when the button turns red.
-- Every raw press is stored; guesses (< 120 ms) are filtered out in the analysis, not here.
CREATE TABLE IF NOT EXISTS physical_rt (
    participant_id INTEGER NOT NULL,
    day            INTEGER NOT NULL,
    trial_number   INTEGER NOT NULL CHECK (trial_number BETWEEN 1 AND 5),
    rt_ms          INTEGER CHECK (rt_ms BETWEEN 1 AND 2000),  -- NULL = no response
    PRIMARY KEY (participant_id, day, trial_number),
    FOREIGN KEY (participant_id, day) REFERENCES daily_logs(participant_id, day) ON DELETE CASCADE
) STRICT;

-- 3 rows per morning: arithmetic within 10 seconds.
CREATE TABLE IF NOT EXISTS cognitive_rt (
    participant_id INTEGER NOT NULL,
    day            INTEGER NOT NULL,
    trial_number   INTEGER NOT NULL CHECK (trial_number BETWEEN 1 AND 3),
    problem        TEXT    NOT NULL,   -- e.g. '17 + 26'
    correct_answer INTEGER NOT NULL,
    given_answer   INTEGER,            -- NULL = no answer (timed out)
    rt_ms          INTEGER CHECK (rt_ms BETWEEN 0 AND 10000),  -- NULL = timed out
    PRIMARY KEY (participant_id, day, trial_number),
    FOREIGN KEY (participant_id, day) REFERENCES daily_logs(participant_id, day) ON DELETE CASCADE,
    -- no answer <=> timed out
    CHECK ((given_answer IS NULL) = (rt_ms IS NULL))
) STRICT;

-- Views: logic that several queries share, written once.

-- One row per logged night, with its length in hours.
CREATE VIEW IF NOT EXISTS sleep_per_night AS
SELECT participant_id,
       day,
       fell_asleep,
       woke_up,
       (julianday(woke_up) - julianday(fell_asleep)) * 24 AS sleep_hours,
       sleep_quality,
       mood
FROM daily_logs;

-- Average physical reaction time per morning. Guess presses (< 120 ms) and
-- missed presses (NULL) are left out.
CREATE VIEW IF NOT EXISTS reaction_time_per_morning AS
SELECT participant_id,
       day,
       AVG(rt_ms) AS avg_rt_ms
FROM physical_rt
WHERE rt_ms >= 120
GROUP BY participant_id, day;

-- Covering index for reaction_time_per_morning: every column it reads, in GROUP BY order,
-- so SQLite never looks up the table rows. Query plans: queries/performance.md.
CREATE INDEX IF NOT EXISTS physical_rt_by_morning ON physical_rt (participant_id, day, rt_ms);
