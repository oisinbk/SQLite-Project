-- Is a person slower after nights they slept less than their own usual amount?
-- Sleep and reaction time are both measured as differences from each person's own average.
-- Guess presses (< 120 ms) are excluded.

WITH
reaction_time_per_morning AS (
    SELECT participant_id,
           day,
           AVG(rt_ms) AS avg_rt_ms
    FROM physical_rt
    WHERE rt_ms >= 120
    GROUP BY participant_id, day
),
sleep_per_night AS (
    SELECT participant_id,
           day,
           (JULIANDAY(woke_up) - JULIANDAY(fell_asleep)) * 24 AS sleep_hours,
           AVG((JULIANDAY(woke_up) - JULIANDAY(fell_asleep)) * 24)
               OVER (PARTITION BY participant_id)             AS usual_sleep_hours
    FROM daily_logs
),
compared_to_usual AS (
    SELECT sleep_per_night.participant_id,
           sleep_per_night.day,
           sleep_per_night.sleep_hours - sleep_per_night.usual_sleep_hours AS sleep_vs_usual_hours,
           reaction_time_per_morning.avg_rt_ms
               - AVG(reaction_time_per_morning.avg_rt_ms)
                     OVER (PARTITION BY reaction_time_per_morning.participant_id) AS rt_vs_usual_ms
    FROM sleep_per_night
    JOIN reaction_time_per_morning
           ON reaction_time_per_morning.participant_id = sleep_per_night.participant_id
          AND reaction_time_per_morning.day            = sleep_per_night.day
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
