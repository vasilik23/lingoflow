-- Allow the English course in learning_funnel_daily and allow EN/IT in checkpoint_completions.
alter table private.learning_funnel_daily
  drop constraint if exists learning_funnel_daily_language_check,
  add constraint learning_funnel_daily_language_check
    check (language in ('pl', 'es', 'it-pilot', 'en', 'all'));

do $$
declare
  c_name text;
begin
  select conname into c_name
  from pg_constraint
  where conrelid = 'public.checkpoint_completions'::regclass
    and contype = 'c'
    and pg_get_constraintdef(oid) like '%course_id%';
  if c_name is not null then
    execute format('alter table public.checkpoint_completions drop constraint %I', c_name);
  end if;
end $$;

alter table public.checkpoint_completions
  drop constraint if exists checkpoint_completions_course_level_check,
  add constraint checkpoint_completions_course_level_check
    check (
      (course_id = 'pl' and level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'))
      or (course_id in ('es', 'en', 'it-pilot') and level in ('A1', 'A2', 'B1', 'B2'))
    );

notify pgrst, 'reload schema';
