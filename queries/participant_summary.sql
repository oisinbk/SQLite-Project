-- One participant at a glance: who they are and their averages over the study.
-- Parameters: ?1 = participant id (used three times, bound once).
-- LEFT JOINs, so a participant with no logged mornings still gets a row (with NULL averages).
-- Views used (defined in schema.sql): sleep_per_night, reaction_time_per_morning.

WITH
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
SELECT participants.id                                      AS participant_id,
       participants.age,
       participants.sex,
       COUNT(participant_sleep.day)                         AS nights_logged,
       ROUND(AVG(participant_sleep.sleep_hours), 2)         AS avg_hours_slept,
       ROUND(AVG(participant_sleep.sleep_quality), 1)       AS avg_sleep_quality,
       ROUND(AVG(participant_sleep.mood), 1)                AS avg_mood,
       ROUND(AVG(participant_reaction_times.avg_rt_ms))     AS avg_rt_ms
FROM participants
LEFT JOIN participant_sleep
       ON participant_sleep.participant_id = participants.id
LEFT JOIN participant_reaction_times
       ON participant_reaction_times.day = participant_sleep.day
WHERE participants.id = ?1
GROUP BY participants.id;
