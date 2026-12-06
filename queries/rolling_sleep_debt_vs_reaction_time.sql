-- Does sleep debt built up over the last 3 nights predict reaction time better than last night alone?
-- Sleep debt for a night = hours slept below the person's own usual (a longer night pays debt back).
-- Reaction time is measured as the difference from each person's own average.
-- Guess presses (< 120 ms) are excluded.
-- Only mornings with all 3 previous nights logged are used, for both predictors: a frame that
-- spans a missing night (or study days 1-2) would add up fewer nights.
-- correlation_with_rt: -1 to 1, higher = more debt goes with slower reactions.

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
debt_per_night AS (
    SELECT participant_id,
           day,
           usual_sleep_hours - sleep_hours AS last_night_debt_hours
    FROM sleep_per_night
),
rolling_debt AS (
    SELECT participant_id,
           day,
           last_night_debt_hours,
           SUM(last_night_debt_hours) OVER last_three_nights AS three_night_debt_hours,
           COUNT(*)                   OVER last_three_nights AS nights_in_frame,
           MIN(day)                   OVER last_three_nights AS first_day_in_frame
    FROM debt_per_night
    WINDOW last_three_nights AS (
        PARTITION BY participant_id
        ORDER BY day
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    )
),
complete_mornings AS (
    SELECT rolling_debt.participant_id,
           rolling_debt.day,
           rolling_debt.last_night_debt_hours,
           rolling_debt.three_night_debt_hours,
           reaction_time_per_morning.avg_rt_ms
               - AVG(reaction_time_per_morning.avg_rt_ms)
                     OVER (PARTITION BY reaction_time_per_morning.participant_id) AS rt_vs_usual_ms
    FROM rolling_debt
    JOIN reaction_time_per_morning
           ON reaction_time_per_morning.participant_id = rolling_debt.participant_id
          AND reaction_time_per_morning.day            = rolling_debt.day
    WHERE rolling_debt.nights_in_frame = 3
      AND rolling_debt.first_day_in_frame = rolling_debt.day - 2
),
predictor_values AS (
    SELECT 'last night only'      AS predictor,
           last_night_debt_hours  AS debt_hours,
           rt_vs_usual_ms
    FROM complete_mornings
    UNION ALL
    SELECT 'last 3 nights summed' AS predictor,
           three_night_debt_hours AS debt_hours,
           rt_vs_usual_ms
    FROM complete_mornings
),
averages_per_predictor AS (
    SELECT predictor,
           COUNT(*)                             AS mornings,
           AVG(debt_hours)                      AS mean_debt_hours,
           AVG(rt_vs_usual_ms)                  AS mean_rt_ms,
           AVG(debt_hours * rt_vs_usual_ms)     AS mean_debt_times_rt,
           AVG(debt_hours * debt_hours)         AS mean_debt_squared,
           AVG(rt_vs_usual_ms * rt_vs_usual_ms) AS mean_rt_squared
    FROM predictor_values
    GROUP BY predictor
),
variance_per_predictor AS (
    SELECT predictor,
           mornings,
           mean_debt_times_rt - mean_debt_hours * mean_rt_ms     AS covariance,
           mean_debt_squared - mean_debt_hours * mean_debt_hours AS debt_variance,
           mean_rt_squared - mean_rt_ms * mean_rt_ms             AS rt_variance
    FROM averages_per_predictor
)
SELECT predictor,
       mornings,
       ROUND(SQRT(debt_variance), 2)                            AS debt_spread_hours,
       ROUND(covariance / debt_variance, 1)                     AS rt_ms_per_hour_of_debt,
       ROUND(covariance / SQRT(debt_variance * rt_variance), 3) AS correlation_with_rt
FROM variance_per_predictor
ORDER BY correlation_with_rt DESC;
