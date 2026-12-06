-- Run after the Spanish spacing migration; fixtures never leave this transaction.
begin;
insert into auth.users(id,email)
values ('b4e59b10-ba19-4115-9010-779b55768bb1','study-review-a@example.invalid');
set local role authenticated;
select set_config('request.jwt.claim.sub','b4e59b10-ba19-4115-9010-779b55768bb1',true);
do $$
declare state public.study_lesson_state; expected int;
begin
  perform public.apply_study_lesson_action('es','intro','save',current_date - 1);
  foreach expected in array array[3,7,14,14] loop
    select * into strict state from public.apply_study_lesson_action('es','intro','review_recalled',current_date);
    if state.due_on is distinct from current_date + expected or state.last_reviewed_on is distinct from current_date then
      raise exception 'Expected % days after successful recall', expected;
    end if;
    select * into strict state from public.apply_study_lesson_action('es','intro','review_hard',current_date);
    if state.due_on is distinct from current_date + expected then
      raise exception 'Duplicate rating altered schedule';
    end if;
    -- Simulate time passing without changing the prior interval.
    update public.study_lesson_state
      set due_on = due_on - expected, last_reviewed_on = last_reviewed_on - expected
      where study_language='es' and lesson_id='intro';
  end loop;
  select * into strict state from public.apply_study_lesson_action('es','intro','review_hard',current_date);
  if state.due_on is distinct from current_date + 1 then
    raise exception 'Difficult recall must return tomorrow';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','intro','review_recalled',current_date + 1);
  if state.due_on is distinct from current_date + 4 then
    raise exception 'Successful recall after difficulty must restart at 3 days';
  end if;
  begin
    perform public.apply_study_lesson_action('it','intro','review_recalled',current_date);
    raise exception 'Spanish recall actions accepted in another course';
  exception when invalid_parameter_value then null; end;
end $$;
rollback;
