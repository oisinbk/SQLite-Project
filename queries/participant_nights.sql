-- One participant's 14 study nights: sleep, mood and reaction time, one row per study day.
-- Parameters: ?1 = participant id (used twice, bound once).
-- Every study day gets a row, so a skipped morning shows up as a row of NULLs.
-- Views used (defined in schema.sql): sleep_per_night, reaction_time_per_morning.

WITH RECURSIVE
study_days AS (
    SELECT 1 AS day
    UNION ALL
    SELECT day + 1
    FROM study_days
    WHERE day < 14
),
-- Filtering inside the CTEs lets SQLite push the filter into the views,
-- so it reads only this participant's rows (see queries/performance.md).
participant_sleep AS (
    SELECT *
    FROM sleep_per_night
    WHERE participant_id = ?1
),
participant_reaction_times AS (
    SELECT *
    FROM reaction_time_per_morning
    WHERE participant_id = ?1
)
SELECT study_days.day,
       date('2026-06-28', '+' || (study_days.day - 1) || ' days') AS morning,
       strftime('%H:%M', participant_sleep.fell_asleep)            AS fell_asleep,
       strftime('%H:%M', participant_sleep.woke_up)                AS woke_up,
       ROUND(participant_sleep.sleep_hours, 2)                     AS hours_slept,
       participant_sleep.sleep_quality,
       participant_sleep.mood,
       ROUND(participant_reaction_times.avg_rt_ms)                 AS avg_rt_ms
FROM study_days
LEFT JOIN participant_sleep
       ON participant_sleep.day = study_days.day
LEFT JOIN participant_reaction_times
       ON participant_reaction_times.day = study_days.day
ORDER BY study_days.day;
