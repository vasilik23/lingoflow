-- A checkpoint receipt is not a lesson completion, review or activity event.
create table public.checkpoint_completions (
  user_id uuid not null references auth.users (id) on delete cascade,
  course_id text not null,
  level text not null,
  unit_id text not null check (unit_id ~ '^[a-z0-9][a-z0-9_-]{0,95}$'),
  completed_on date not null,
  primary key (user_id, course_id, level, unit_id),
  check (
    (course_id = 'pl' and level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'))
    or (course_id = 'es' and level in ('A1', 'A2', 'B1', 'B2'))
  )
);

alter table public.checkpoint_completions enable row level security;

-- Remove automatic/default table grants. Only Django's privileged writer can
-- insert after grading, while learners have only their own read access.
revoke all on public.checkpoint_completions from public, anon, authenticated, service_role;
grant select on public.checkpoint_completions to authenticated;
grant select, insert on public.checkpoint_completions to service_role;
create policy checkpoint_completions_select_own on public.checkpoint_completions
  for select to authenticated using ((select auth.uid()) = user_id);

notify pgrst, 'reload schema';
