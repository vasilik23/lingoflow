-- Operator-only, read-only snapshot. Never expose as a public endpoint.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';

WITH limits AS (
    -- Cohorts are Monday–Sunday in the app's default Warsaw calendar.
    -- The latest six start dates are excluded, then rounded down to keep whole weeks.
    SELECT date_trunc('week', (current_timestamp AT TIME ZONE 'Europe/Warsaw')::date - 6)::date
           AS cohort_end
),
eligible AS MATERIALIZED (
    SELECT p.id,
           (p.activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date AS first_day
    FROM public.profiles p
    CROSS JOIN limits
    WHERE p.activity_tracking_started_at >= ((cohort_end - 56)::timestamp AT TIME ZONE 'Europe/Warsaw')
      AND p.activity_tracking_started_at <  (cohort_end::timestamp AT TIME ZONE 'Europe/Warsaw')
),
credited AS (
    SELECT e.id, (l.completed_at AT TIME ZONE 'Europe/Warsaw')::date AS day
    FROM eligible e
    JOIN public.lesson_completions l ON l.user_id = e.id
    WHERE l.completed_at >= (e.first_day::timestamp AT TIME ZONE 'Europe/Warsaw')
      AND l.completed_at < ((e.first_day + 7)::timestamp AT TIME ZONE 'Europe/Warsaw')
    UNION
    SELECT e.id, s.completed_on
    FROM eligible e
    JOIN public.study_lesson_state s ON s.user_id = e.id
    WHERE s.study_language IN ('es', 'it-pilot')
      AND s.completed_on IN (e.first_day, e.first_day + 6)
      AND s.lesson_id NOT LIKE 'es-err-%'
      AND s.lesson_id NOT LIKE 'vocab-%'
      AND s.lesson_id NOT LIKE 'checkpoint-%'
),
account_flags AS (
    SELECT e.id, date_trunc('week', e.first_day)::date AS week_started,
           coalesce(bool_or(c.day = e.first_day), false) AS reached_day_1,
           coalesce(bool_or(c.day = e.first_day + 6), false) AS reached_day_7
    FROM eligible e
    LEFT JOIN credited c ON c.id = e.id
    GROUP BY e.id, e.first_day
),
weekly AS (
    SELECT week_started,
           count(*) AS observed_accounts,
           count(*) FILTER (WHERE reached_day_1) AS day_1,
           count(*) FILTER (WHERE reached_day_1 AND reached_day_7) AS day_7_of_day_1
    FROM account_flags
    GROUP BY week_started
),
suppressed AS (
    SELECT *,
           day_1 >= 10 AND observed_accounts - day_1 >= 10 AS show_day_1,
           day_7_of_day_1 >= 10 AND day_1 - day_7_of_day_1 >= 10 AS show_day_7
    FROM weekly
    WHERE observed_accounts >= 10
)
SELECT week_started, observed_accounts,
       CASE WHEN show_day_1 THEN day_1 END AS completed_on_day_1,
       CASE WHEN show_day_1 THEN round(100.0 * day_1 / observed_accounts, 1) END AS day_1_pct,
       CASE WHEN show_day_1 AND show_day_7 THEN day_7_of_day_1 END AS completed_again_on_day_7,
       CASE WHEN show_day_1 AND show_day_7 THEN round(100.0 * day_7_of_day_1 / day_1, 1) END AS day_7_of_day_1_pct
FROM suppressed
ORDER BY week_started;

COMMIT;
