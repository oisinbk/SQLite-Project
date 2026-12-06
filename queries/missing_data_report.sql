-- How many mornings are missing on each study day, and are they one-off skips or dropouts?
-- A participant counts as dropped out from the day after their last logged morning,
-- so a skip on day 14 cannot be told apart from a dropout and is counted as one.

WITH RECURSIVE
study_days AS (
    SELECT 1 AS day
    UNION ALL
    SELECT day + 1
    FROM study_days
    WHERE day < 14
),
expected_mornings AS (
    SELECT participants.id AS participant_id,
           study_days.day
    FROM participants
    CROSS JOIN study_days
),
last_logged_day AS (
    SELECT participants.id                  AS participant_id,
           COALESCE(MAX(daily_logs.day), 0) AS last_day
    FROM participants
    LEFT JOIN daily_logs
           ON daily_logs.participant_id = participants.id
    GROUP BY participants.id
),
morning_status AS (
    SELECT expected_mornings.participant_id,
           expected_mornings.day,
           CASE
               WHEN daily_logs.participant_id IS NOT NULL            THEN 'logged'
               WHEN expected_mornings.day < last_logged_day.last_day THEN 'skipped'
               ELSE                                                       'dropped_out'
           END AS status
    FROM expected_mornings
    LEFT JOIN daily_logs
           ON daily_logs.participant_id = expected_mornings.participant_id
          AND daily_logs.day            = expected_mornings.day
    JOIN last_logged_day
           ON last_logged_day.participant_id = expected_mornings.participant_id
)
SELECT day,
       COUNT(*) FILTER (WHERE status = 'logged')                              AS logged,
       COUNT(*) FILTER (WHERE status != 'logged')                             AS missing,
       COUNT(*) FILTER (WHERE status = 'skipped')                             AS skipped,
       COUNT(*) FILTER (WHERE status = 'dropped_out')                         AS dropped_out,
       COUNT(*) FILTER (WHERE status != 'dropped_out')                        AS still_active,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'logged') / COUNT(*), 1) AS logged_percent
FROM morning_status
GROUP BY day
ORDER BY day;
