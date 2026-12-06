-- A. Is a person slower after nights they slept less than their own usual amount?
-- Sleep and reaction time are both measured as differences from each person's own average.
-- Guess presses (< 120 ms) are excluded.

WITH
rt_per_morning AS (
    SELECT participant_id, day, AVG(rt_ms) AS avg_rt
    FROM physical_rt
    WHERE rt_ms >= 120
    GROUP BY participant_id, day
),
sleep_per_night AS (
    SELECT participant_id, day,
           (julianday(woke_up) - julianday(fell_asleep)) * 24 AS hours,
           AVG((julianday(woke_up) - julianday(fell_asleep)) * 24)
               OVER (PARTITION BY participant_id) AS usual_hours
    FROM daily_logs
),
compared_to_usual AS (
    SELECT sleep.participant_id, sleep.day,
           sleep.hours - sleep.usual_hours AS sleep_vs_usual,
           rt.avg_rt - AVG(rt.avg_rt) OVER (PARTITION BY rt.participant_id) AS rt_vs_usual
    FROM sleep_per_night AS sleep
    JOIN rt_per_morning AS rt USING (participant_id, day)
)
SELECT CASE
           WHEN sleep_vs_usual < -2 THEN '1) over 2 h less than usual'
           WHEN sleep_vs_usual < -1 THEN '2) 1-2 h less'
           WHEN sleep_vs_usual <= 1 THEN '3) usual (within 1 h)'
           WHEN sleep_vs_usual <= 2 THEN '4) 1-2 h more'
           ELSE                          '5) over 2 h more'
       END                           AS night,
       COUNT(*)                      AS mornings,
       ROUND(AVG(sleep_vs_usual), 2) AS avg_sleep_vs_usual_h,
       ROUND(AVG(rt_vs_usual), 1)    AS avg_rt_vs_usual_ms
FROM compared_to_usual
GROUP BY night
ORDER BY night;
