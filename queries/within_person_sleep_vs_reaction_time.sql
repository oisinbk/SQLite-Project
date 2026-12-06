-- Is a person slower after nights they slept less than their own usual amount?
-- Sleep and reaction time are both measured as differences from each person's own average.
-- Guess presses (< 120 ms) are excluded.
-- Views used (defined in schema.sql): sleep_per_night, reaction_time_per_morning.

WITH
sleep_with_usual AS (
    SELECT participant_id,
           day,
           sleep_hours,
           AVG(sleep_hours) OVER (PARTITION BY participant_id) AS usual_sleep_hours
    FROM sleep_per_night
),
compared_to_usual AS (
    SELECT sleep_with_usual.participant_id,
           sleep_with_usual.day,
           sleep_with_usual.sleep_hours - sleep_with_usual.usual_sleep_hours AS sleep_vs_usual_hours,
           reaction_time_per_morning.avg_rt_ms
               - AVG(reaction_time_per_morning.avg_rt_ms)
                     OVER (PARTITION BY reaction_time_per_morning.participant_id) AS rt_vs_usual_ms
    FROM sleep_with_usual
    JOIN reaction_time_per_morning
           ON reaction_time_per_morning.participant_id = sleep_with_usual.participant_id
          AND reaction_time_per_morning.day            = sleep_with_usual.day
)
SELECT CASE
           WHEN sleep_vs_usual_hours < -2 THEN '1) over 2 h less than usual'
           WHEN sleep_vs_usual_hours < -1 THEN '2) 1-2 h less'
           WHEN sleep_vs_usual_hours <= 1 THEN '3) usual (within 1 h)'
           WHEN sleep_vs_usual_hours <= 2 THEN '4) 1-2 h more'
           ELSE                                '5) over 2 h more'
       END                                 AS sleep_vs_usual_group,
       COUNT(*)                            AS mornings,
       ROUND(AVG(sleep_vs_usual_hours), 2) AS avg_sleep_vs_usual_hours,
       ROUND(AVG(rt_vs_usual_ms), 1)       AS avg_rt_vs_usual_ms
FROM compared_to_usual
GROUP BY sleep_vs_usual_group
ORDER BY sleep_vs_usual_group;
