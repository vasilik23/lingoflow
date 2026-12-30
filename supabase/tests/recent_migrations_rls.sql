-- Rollback-only RLS/grants/constraints verification for recent migrations:
-- 20261223173000_user_subscriptions, 20261227110000_user_course_preferences, 20261227190000_allow_en_in_funnel_and_checkpoints.
begin;

insert into auth.users(id, email) values
  ('a1000000-0000-4000-8000-000000000001', 'sub-a@example.invalid'),
  ('a1000000-0000-4000-8000-000000000002', 'sub-b@example.invalid');

-- 1. user_subscriptions: service_role writes; authenticated reads own only, cannot mutate; anon has no access.
set local role service_role;
insert into public.user_subscriptions(user_id, plan, status, provider, provider_customer_id, provider_subscription_id)
values ('a1000000-0000-4000-8000-000000000001', 'pro', 'active', 'stripe', 'cus_a', 'sub_a');

set local role authenticated;
select set_config('request.jwt.claim.sub', 'a1000000-0000-4000-8000-000000000001', true);
do $$ begin
  if (select count(*) from public.user_subscriptions) <> 1 then
    raise exception 'Owner could not read own subscription';
  end if;
  if has_table_privilege('authenticated', 'public.user_subscriptions', 'INSERT')
     or has_table_privilege('authenticated', 'public.user_subscriptions', 'UPDATE')
     or has_table_privilege('authenticated', 'public.user_subscriptions', 'DELETE') then
    raise exception 'Authenticated must not have write privileges on user_subscriptions';
  end if;
end $$;

select set_config('request.jwt.claim.sub', 'a1000000-0000-4000-8000-000000000002', true);
do $$ begin
  if (select count(*) from public.user_subscriptions) <> 0 then
    raise exception 'Foreign user read another subscription';
  end if;
end $$;

-- 2. user_course_preferences: owner manages own; foreign blocked; invalid level rejected.
select set_config('request.jwt.claim.sub', 'a1000000-0000-4000-8000-000000000001', true);
insert into public.user_course_preferences(user_id, course_id, level)
values ('a1000000-0000-4000-8000-000000000001', 'en', 'B1');

do $$ begin
  if (select level from public.user_course_preferences where course_id = 'en') <> 'B1' then
    raise exception 'Owner could not read own course preference';
  end if;
  begin
    insert into public.user_course_preferences(user_id, course_id, level)
    values ('a1000000-0000-4000-8000-000000000001', 'en', 'Z9');
    raise exception 'Invalid level was accepted';
  exception when check_violation then null; end;
  begin
    insert into public.user_course_preferences(user_id, course_id, level)
    values ('a1000000-0000-4000-8000-000000000002', 'en', 'A2');
    raise exception 'Foreign course preference insert allowed';
  exception when insufficient_privilege then null; end;
end $$;

select set_config('request.jwt.claim.sub', 'a1000000-0000-4000-8000-000000000002', true);
do $$ begin
  if (select count(*) from public.user_course_preferences) <> 0 then
    raise exception 'Foreign user read another course preference';
  end if;
end $$;

set local role anon;
do $$ begin
  if has_table_privilege('anon', 'public.user_subscriptions', 'SELECT')
     or has_table_privilege('anon', 'public.user_course_preferences', 'SELECT') then
    raise exception 'Anon must not have access to subscriptions or course preferences';
  end if;
end $$;

-- 3. allow_en_in_funnel_and_checkpoints: 'en' accepted in both tables.
set local role service_role;
insert into private.learning_funnel_daily(day, event, language, lesson, total)
values (current_date, 'lesson_open', 'en', 'en-a1-cafe-reading', 1)
on conflict do nothing;

insert into public.checkpoint_completions(user_id, course_id, level, unit_id, completed_on)
values ('a1000000-0000-4000-8000-000000000001', 'en', 'A1', 'en-a1-u1', current_date);

rollback;
