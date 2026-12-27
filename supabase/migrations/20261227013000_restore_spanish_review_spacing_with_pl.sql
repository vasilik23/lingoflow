-- Restore opt-in Spanish recall spacing ('review_recalled', 'review_hard', 3/7/14-day intervals)
-- while keeping 'pl' permitted in study_lesson_state for shared quick trainers and word decks.
create or replace function public.apply_study_lesson_action(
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
    or p_lesson_id is null or p_lesson_id !~ '^[a-z0-9][a-z0-9-]{0,63}$'
    or p_action is null or p_action not in ('finish', 'save', 'review', 'import', 'review_recalled', 'review_hard')
    or (p_action in ('review_recalled', 'review_hard') and p_study_language <> 'es')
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
      set due_on = p_today + case
        when p_action <> 'review_recalled' then 1
        when coalesce(due_on - last_reviewed_on, 1) < 3 then 3
        when due_on - last_reviewed_on < 7 then 7
        else 14
      end, last_reviewed_on = p_today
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
