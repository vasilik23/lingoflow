-- Run as the database operator on a database with Study Lesson State migration.
-- All synthetic Auth users, roles and review dates are rolled back.
begin;
insert into auth.users(id,email) values
 ('b4e59b10-ba19-4115-9010-779b55768bb1','study-review-a@example.invalid'),
 ('b4e59b10-ba19-4115-9010-779b55768bb2','study-review-b@example.invalid');

set local role authenticated;
select set_config('request.jwt.claim.sub','b4e59b10-ba19-4115-9010-779b55768bb1',true);
do $$
declare state public.study_lesson_state;
begin
  select * into strict state from public.apply_study_lesson_action('es','intro','finish',current_date);
  if state.completed_on is distinct from current_date or state.due_on is not null then
    raise exception 'Completing a lesson unexpectedly saved its phrase';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','directions','save',current_date);
  if state.completed_on is not null or state.due_on is distinct from (current_date + 1) then
    raise exception 'Saving a phrase unexpectedly completed the lesson';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','directions','review',current_date);
  if state.last_reviewed_on is not null or state.due_on is distinct from (current_date + 1) then
    raise exception 'A review was accepted before due date';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','directions','review',current_date + 1);
  if state.last_reviewed_on is distinct from (current_date + 1) or state.due_on is distinct from (current_date + 2) then
    raise exception 'Due review did not advance one day';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','directions','review',current_date + 1);
  if state.last_reviewed_on is distinct from (current_date + 1) or state.due_on is distinct from (current_date + 2) then
    raise exception 'Duplicate review advanced the schedule twice';
  end if;
  select * into strict state from public.apply_study_lesson_action('es','cafe','import',current_date,current_date - 2);
  if state.due_on is distinct from (current_date - 2) then
    raise exception 'Legacy due date was not retained';
  end if;
  perform public.apply_study_lesson_action('es','cafe','review',current_date);
  select * into strict state from public.apply_study_lesson_action('es','cafe','import',current_date,current_date - 2);
  if state.due_on is distinct from (current_date + 1) or state.last_reviewed_on is distinct from current_date then
    raise exception 'A replayed legacy import overwrote a newer account schedule';
  end if;
  perform public.apply_study_lesson_action('it','intro','finish',current_date);
  if (select count(*) from public.study_lesson_state where lesson_id='intro') <> 2 then
    raise exception 'Course namespaces are not independent';
  end if;
  begin
    perform public.apply_study_lesson_action('pl','intro','finish',current_date);
    raise exception 'The Polish namespace is accepted';
  exception when invalid_parameter_value then null; end;
  begin
    insert into public.study_lesson_state(user_id,study_language,lesson_id)
    values ('b4e59b10-ba19-4115-9010-779b55768bb2','es','foreign');
    raise exception 'Foreign insert allowed';
  exception when insufficient_privilege then null; end;
  begin
    update public.study_lesson_state set study_language='it';
    raise exception 'A row can be reassigned to a different study language';
  exception when insufficient_privilege then null; end;
  begin
    delete from public.study_lesson_state;
    raise exception 'Direct deletion allowed';
  exception when insufficient_privilege then null; end;
end $$;

select set_config('request.jwt.claim.sub','b4e59b10-ba19-4115-9010-779b55768bb2',true);
do $$
declare affected integer; state public.study_lesson_state;
begin
  if exists(select from public.study_lesson_state) then raise exception 'Foreign account data exposed'; end if;
  update public.study_lesson_state set due_on=current_date;
  get diagnostics affected=row_count;
  if affected <> 0 then raise exception 'Foreign account state changed'; end if;
  select * into strict state from public.apply_study_lesson_action('es','cafe','save',current_date);
  if state.user_id is distinct from 'b4e59b10-ba19-4115-9010-779b55768bb2'::uuid
    or state.last_reviewed_on is not null then
    raise exception 'The RPC did not isolate accounts';
  end if;
end $$;

set local role anon;
do $$ begin
  begin
    perform * from public.study_lesson_state;
    raise exception 'Anonymous state access allowed';
  exception when insufficient_privilege then null; end;
  begin
    perform public.apply_study_lesson_action('es','cafe','save',current_date);
    raise exception 'Anonymous scheduling allowed';
  exception when insufficient_privilege then null; end;
end $$;

reset role;
delete from auth.users where id='b4e59b10-ba19-4115-9010-779b55768bb1';
do $$ begin
  if exists(select from public.study_lesson_state where user_id='b4e59b10-ba19-4115-9010-779b55768bb1')
     or not exists(select from public.study_lesson_state where user_id='b4e59b10-ba19-4115-9010-779b55768bb2')
  then raise exception 'Account deletion did not cascade selectively'; end if;
end $$;
rollback;
