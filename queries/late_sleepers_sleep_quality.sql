-- Do people who fall asleep later rate their sleep quality lower, even at the same sleep duration?
-- Rows = sleep duration, columns = bedtime, cells = average sleep quality (1-10).
-- Nights with an unanswered sleep quality question are left out.

WITH
answered_nights AS (
    SELECT (JULIANDAY(woke_up) - JULIANDAY(fell_asleep)) * 24 AS sleep_hours,
           TIME(fell_asleep)                                  AS bedtime,
           sleep_quality
    FROM daily_logs
    WHERE sleep_quality IS NOT NULL
),
grouped_nights AS (
    SELECT CASE
               WHEN sleep_hours < 5 THEN '1) under 5 h'
               WHEN sleep_hours < 6 THEN '2) 5-6 h'
               WHEN sleep_hours < 7 THEN '3) 6-7 h'
               WHEN sleep_hours < 8 THEN '4) 7-8 h'
               WHEN sleep_hours < 9 THEN '5) 8-9 h'
               ELSE                      '6) 9 h or more'
           END AS sleep_duration_group,
           -- Bedtimes run from the evening (previous date) into the early morning,
           -- so anything from noon onward counts as "before midnight".
           CASE
               WHEN bedtime >= '12:00' THEN 'before_midnight'
               WHEN bedtime <  '01:00' THEN 'midnight_to_1am'
               WHEN bedtime <  '02:00' THEN 'one_to_2am'
               ELSE                         'after_2am'
           END AS bedtime_group,
           sleep_quality
    FROM answered_nights
)
SELECT sleep_duration_group,
       COUNT(*)                                                                      AS nights,
       ROUND(AVG(sleep_quality) FILTER (WHERE bedtime_group = 'before_midnight'), 2) AS before_midnight,
       ROUND(AVG(sleep_quality) FILTER (WHERE bedtime_group = 'midnight_to_1am'), 2) AS midnight_to_1am,
       ROUND(AVG(sleep_quality) FILTER (WHERE bedtime_group = 'one_to_2am'), 2)      AS one_to_2am,
       ROUND(AVG(sleep_quality) FILTER (WHERE bedtime_group = 'after_2am'), 2)       AS after_2am
FROM grouped_nights
GROUP BY sleep_duration_group
ORDER BY sleep_duration_group;
