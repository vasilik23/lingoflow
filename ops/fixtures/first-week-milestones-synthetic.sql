-- Disposable fixture database only. Synthetic rows; no application credentials.
CREATE TABLE public.profiles (id integer PRIMARY KEY, activity_tracking_started_at timestamptz);
CREATE TABLE public.lesson_completions (user_id integer, completed_at timestamptz);
CREATE TABLE public.study_lesson_state (
    user_id integer, study_language text, lesson_id text, completed_on date
);

WITH base AS (
    SELECT date_trunc('week', (current_timestamp AT TIME ZONE 'Europe/Warsaw')::date - 6)::date AS cutoff
)
INSERT INTO public.profiles
SELECT n, ((cutoff + CASE
    WHEN n <= 40 THEN -6
    WHEN n <= 49 THEN -13
    WHEN n <= 69 THEN -20
    ELSE 1 END)::timestamp + interval '15 minutes') AT TIME ZONE 'Europe/Warsaw'
FROM base CROSS JOIN generate_series(1, 109) n;

-- Polish dates near local midnight, two same-day activities for the same person.
INSERT INTO public.lesson_completions
SELECT id, activity_tracking_started_at + interval '10 minutes' FROM public.profiles WHERE id <= 25
UNION ALL
SELECT id, activity_tracking_started_at + interval '20 minutes' FROM public.profiles WHERE id <= 25;
INSERT INTO public.lesson_completions
SELECT id, activity_tracking_started_at + interval '6 days 1 hour' FROM public.profiles WHERE id <= 6;

-- Overlap, cross-course returns, right/left day boundaries, small cells, and irrelevant state.
INSERT INTO public.study_lesson_state
SELECT id, 'es', 'cafe', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date
FROM public.profiles WHERE id <= 25 OR id IN (50, 51)
UNION ALL
SELECT id, 'it-pilot', 'reading-menu', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + 6
FROM public.profiles WHERE id <= 12 OR id = 26
UNION ALL
SELECT id, 'es', 'vocab-test', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + 6
FROM public.profiles WHERE id BETWEEN 13 AND 25
UNION ALL
SELECT id, 'es', 'es-err-test', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + 6
FROM public.profiles WHERE id BETWEEN 13 AND 25
UNION ALL
SELECT id, 'es', 'cafe-two', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + 7
FROM public.profiles WHERE id BETWEEN 13 AND 25;
