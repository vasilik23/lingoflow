-- Operator-only, read-only snapshot. Never expose as a public endpoint.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';

WITH limits AS (
    -- Only whole Monday–Sunday cohorts whose last member has had a full D+7.
    SELECT date_trunc('week', (current_timestamp AT TIME ZONE 'Europe/Warsaw')::date - 7)::date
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
      AND l.completed_at < ((e.first_day + 8)::timestamp AT TIME ZONE 'Europe/Warsaw')
    UNION
    SELECT e.id, s.completed_on
    FROM eligible e
    JOIN public.study_lesson_state s ON s.user_id = e.id
    WHERE s.study_language IN ('pl', 'es', 'en', 'it-pilot')
      AND s.completed_on IN (e.first_day, e.first_day + 1, e.first_day + 7)
      AND s.lesson_id NOT LIKE 'es-err-%'
      AND s.lesson_id NOT LIKE 'vocab-%'
      AND s.lesson_id NOT LIKE 'checkpoint-%'
),
account_flags AS (
    SELECT e.id, date_trunc('week', e.first_day)::date AS week_started,
           coalesce(bool_or(c.day = e.first_day), false) AS reached_d0,
           coalesce(bool_or(c.day = e.first_day + 1), false) AS reached_d1,
           coalesce(bool_or(c.day = e.first_day + 7), false) AS reached_d7
    FROM eligible e
    LEFT JOIN credited c ON c.id = e.id
    GROUP BY e.id, e.first_day
),
weekly AS (
    SELECT week_started,
           count(*) AS observed_accounts,
           count(*) FILTER (WHERE reached_d0) AS d0,
           count(*) FILTER (WHERE reached_d0 AND reached_d1) AS d1_of_d0,
           count(*) FILTER (WHERE reached_d0 AND reached_d7) AS d7_of_d0
    FROM account_flags
    GROUP BY week_started
),
suppressed AS (
    SELECT *,
           d0 >= 10 AND observed_accounts - d0 >= 10 AS show_d0,
           d1_of_d0 >= 10 AND d0 - d1_of_d0 >= 10 AS show_d1,
           d7_of_d0 >= 10 AND d0 - d7_of_d0 >= 10 AS show_d7
    FROM weekly
    WHERE observed_accounts >= 10
)
SELECT week_started, observed_accounts,
       CASE WHEN show_d0 THEN d0 END AS completed_on_d0,
       CASE WHEN show_d0 THEN round(100.0 * d0 / observed_accounts, 1) END AS completion_d0_pct,
       CASE WHEN show_d0 AND show_d1 THEN d1_of_d0 END AS returned_on_d1,
       CASE WHEN show_d0 AND show_d1 THEN round(100.0 * d1_of_d0 / d0, 1) END AS return_d1_pct,
       CASE WHEN show_d0 AND show_d7 THEN d7_of_d0 END AS returned_on_d7,
       CASE WHEN show_d0 AND show_d7 THEN round(100.0 * d7_of_d0 / d0, 1) END AS return_d7_pct
FROM suppressed
ORDER BY week_started;

COMMIT;
