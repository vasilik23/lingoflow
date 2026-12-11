set role service_role;
select public.count_learning_funnel('today_open', 'it-pilot', '');
select public.count_learning_funnel('lesson_open', 'it-pilot', 'reading-hotel');
select public.count_learning_funnel('lesson_complete', 'it-pilot', 'reading-hotel');
select public.count_learning_funnel('lesson_complete', 'it-pilot', 'reading-hotel');

do $$
begin
  if (select count(*) from private.learning_funnel_daily where language = 'it-pilot') <> 3
    or (select total from private.learning_funnel_daily
        where language = 'it-pilot' and event = 'lesson_complete' and lesson = 'reading-hotel') is distinct from 2::bigint
    or (select total from private.learning_funnel_daily
        where language = 'es' and event = 'today_open' and lesson = '') is distinct from 2::bigint then
    raise exception 'expected Italian aggregates and unchanged Spanish totals';
  end if;
  begin
    perform public.count_learning_funnel('lesson_open', 'unknown-course', 'reading-hotel');
    raise exception 'unexpected course dimension';
  exception when check_violation then null;
  end;
end;
$$;
reset role;

do $$
begin
  if not (select relrowsecurity from pg_class where oid = 'private.learning_funnel_daily'::regclass)
    or has_function_privilege('authenticated', 'public.count_learning_funnel(text,text,text)', 'execute')
    or has_function_privilege('anon', 'public.count_learning_funnel(text,text,text)', 'execute')
    or has_table_privilege('authenticated', 'private.learning_funnel_daily', 'insert, select, update')
    or has_table_privilege('anon', 'private.learning_funnel_daily', 'insert, select, update') then
    raise exception 'funnel storage or RPC exposed to learners';
  end if;
end;
$$;
