-- Additive, account-owned completion/scheduling for non-Polish lessons.
-- Phrases and free-text answers are not stored. Do not backfill old browser
-- schedules server-side; the application may import a verified owner cookie.
create table public.study_lesson_state (
  user_id uuid not null references auth.users(id) on delete cascade,
  study_language text not null check (
    study_language ~ '^[a-z]{2,3}(-[a-z0-9]{2,8}){0,2}$'
    and split_part(study_language, '-', 1) <> 'pl'
  ),
  lesson_id text not null check (lesson_id ~ '^[a-z0-9][a-z0-9-]{0,63}$'),
  completed_on date,
  due_on date,
  last_reviewed_on date,
  primary key (user_id, study_language, lesson_id),
  check (last_reviewed_on is null or (due_on is not null and last_reviewed_on < due_on))
);

alter table public.study_lesson_state enable row level security;
revoke all on table public.study_lesson_state from public, anon, authenticated;
grant select on table public.study_lesson_state to authenticated;
grant insert (user_id, study_language, lesson_id, completed_on, due_on)
  on table public.study_lesson_state to authenticated;
grant update (completed_on, due_on, last_reviewed_on)
  on table public.study_lesson_state to authenticated;

create policy study_lesson_state_read_own on public.study_lesson_state
  for select to authenticated using ((select auth.uid()) = user_id);
create policy study_lesson_state_insert_own on public.study_lesson_state
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy study_lesson_state_update_own on public.study_lesson_state
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create function public.apply_study_lesson_action(
  p_study_language text,
  p_lesson_id text,
  p_action text,
  p_today date,
  p_legacy_due_on date default null
)
returns setof public.study_lesson_state
language plpgsql
security invoker
set search_path = ''
as $$
declare
  owner_id uuid := auth.uid();
begin
  if owner_id is null then
    raise insufficient_privilege using message = 'Authentication required';
  end if;
  if p_study_language is null
    or p_study_language !~ '^[a-z]{2,3}(-[a-z0-9]{2,8}){0,2}$'
    or pg_catalog.split_part(p_study_language, '-', 1) = 'pl'
    or p_lesson_id is null or p_lesson_id !~ '^[a-z0-9][a-z0-9-]{0,63}$'
    or p_action is null or p_action not in ('finish', 'save', 'review', 'import')
    or p_today is null or p_today not between current_date - 1 and current_date + 1
    or (p_action <> 'import' and p_legacy_due_on is not null) then
    raise invalid_parameter_value using message = 'Invalid study action';
  end if;

  if p_action = 'finish' then
    insert into public.study_lesson_state as existing (user_id, study_language, lesson_id, completed_on)
    values (owner_id, p_study_language, p_lesson_id, p_today)
    on conflict (user_id, study_language, lesson_id) do update
      set completed_on = excluded.completed_on
      where existing.completed_on is null;
  elsif p_action = 'save' then
    insert into public.study_lesson_state as existing (user_id, study_language, lesson_id, due_on)
    values (owner_id, p_study_language, p_lesson_id, p_today + 1)
    on conflict (user_id, study_language, lesson_id) do update
      set due_on = excluded.due_on
      where existing.due_on is null;
  elsif p_action = 'import' then
    if p_study_language <> 'es' or p_lesson_id <> 'cafe' or p_legacy_due_on is null
      or p_legacy_due_on not between p_today - 31 and p_today + 1 then
      raise invalid_parameter_value using message = 'Invalid legacy study schedule';
    end if;
    insert into public.study_lesson_state as existing (user_id, study_language, lesson_id, due_on)
    values (owner_id, p_study_language, p_lesson_id, p_legacy_due_on)
    on conflict (user_id, study_language, lesson_id) do update
      set due_on = excluded.due_on
      where existing.due_on is null;
  else
    -- PostgreSQL rechecks this condition after a concurrent update. A replay
    -- or two devices finishing today's same review cannot advance it twice.
    update public.study_lesson_state
      set due_on = p_today + 1, last_reviewed_on = p_today
      where user_id = owner_id and study_language = p_study_language and lesson_id = p_lesson_id
        and due_on <= p_today
        and (last_reviewed_on is null or last_reviewed_on < p_today);
  end if;

  return query
    select s.* from public.study_lesson_state s
    where s.user_id = owner_id and s.study_language = p_study_language and s.lesson_id = p_lesson_id;
end;
$$;

revoke all on function public.apply_study_lesson_action(text, text, text, date, date)
  from public, anon, authenticated;
grant execute on function public.apply_study_lesson_action(text, text, text, date, date)
  to authenticated;

notify pgrst, 'reload schema';
