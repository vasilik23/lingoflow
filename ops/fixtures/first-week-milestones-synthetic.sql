-- Disposable fixture database only. Synthetic rows; no application credentials.
CREATE TABLE public.profiles (id integer PRIMARY KEY, activity_tracking_started_at timestamptz);
CREATE TABLE public.lesson_completions (user_id integer, completed_at timestamptz);
CREATE TABLE public.study_lesson_state (
    user_id integer, study_language text, lesson_id text, completed_on date
);

WITH base AS (
    SELECT date_trunc('week', (current_timestamp AT TIME ZONE 'Europe/Warsaw')::date - 7)::date AS cutoff
)
INSERT INTO public.profiles
SELECT n, ((cutoff + CASE
    WHEN n <= 40 THEN -6
    WHEN n <= 49 THEN -13
    WHEN n <= 69 THEN -20
    WHEN n <= 109 THEN -27
    ELSE 6 END)::timestamp + interval '15 minutes') AT TIME ZONE 'Europe/Warsaw'
FROM base CROSS JOIN generate_series(1, 149) n;

-- Real catalog attempts near local midnight, two same-day activities for the same person.
INSERT INTO public.lesson_completions
SELECT id, activity_tracking_started_at + interval '10 minutes' FROM public.profiles
WHERE id <= 25 OR id BETWEEN 70 AND 94 OR id BETWEEN 110 AND 134
UNION ALL
SELECT id, activity_tracking_started_at + interval '20 minutes' FROM public.profiles WHERE id <= 25;

-- Late evening before D+1 must not count; Warsaw midnight on D+1 and D+7 does.
-- timestamp without time zone arithmetic keeps fixture dates stable on DST boundaries.
INSERT INTO public.lesson_completions
SELECT p.id, ((p.activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + e.day
               + e.clock) AT TIME ZONE 'Europe/Warsaw'
FROM public.profiles p
JOIN (VALUES (0, time '23:59', 17, 25), (1, time '00:00', 1, 6), (7, time '00:00', 1, 6),
             (1, time '00:00', 70, 71), (7, time '00:00', 70, 75))
     e(day, clock, lo, hi) ON p.id BETWEEN e.lo AND e.hi;

-- Account appears only once per day across sources and courses. Non-lesson bookkeeping and
-- other dates do not count. A return without a first-day completion is not in the numerator.
INSERT INTO public.study_lesson_state
SELECT id, 'es', events.lesson, (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + events.day
FROM public.profiles
JOIN (VALUES ('cafe', 0, 1, 25), ('cafe', 0, 50, 51), ('cafe-two', 1, 1, 15),
             ('cafe-three', 1, 26, 26), ('cafe-four', 7, 26, 26),
             ('vocab-test', 1, 16, 25), ('es-err-test', 1, 16, 25), ('checkpoint-test', 7, 13, 25),
             ('cafe-early', 6, 13, 25), ('cafe-late', 8, 13, 25))
     events(lesson, day, lo, hi) ON id BETWEEN events.lo AND events.hi
UNION ALL
SELECT id, 'it-pilot', 'reading-menu', (activity_tracking_started_at AT TIME ZONE 'Europe/Warsaw')::date + 7
FROM public.profiles WHERE id <= 12 OR id BETWEEN 70 AND 81;
