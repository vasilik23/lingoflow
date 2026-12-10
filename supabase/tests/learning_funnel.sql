set role service_role;
select public.count_learning_funnel('today_open', 'es', '');
select public.count_learning_funnel('today_open', 'es', '');
select public.count_learning_funnel('lesson_open', 'es', 'cafe');
select public.count_learning_funnel('lesson_open', 'es', 'cafe');
select public.count_learning_funnel('audio_play', 'pl', 'words');
select public.count_learning_funnel('lesson_complete', 'pl', 'words');
do $$
begin
  if (select count(*) from private.learning_funnel_daily) <> 5
    or (select total from private.learning_funnel_daily where event = 'lesson_open') is distinct from 2::bigint
    or (select total from private.learning_funnel_daily where event = 'day_two_open') is distinct from 1::bigint then
    raise exception 'expected five aggregates and an atomic lesson count';
  end if;
  begin
    perform public.count_learning_funnel('day_two_open', 'es', '');
    raise exception 'client may not submit a derived event';
  exception when invalid_parameter_value then null;
  end;
  begin
    perform public.count_learning_funnel('audio_play', 'unbounded', 'cafe');
    raise exception 'unexpected language dimension';
  exception when check_violation then null;
  end;
end;
$$;
reset role;

do $$
begin
  if has_function_privilege('authenticated', 'public.count_learning_funnel(text,text,text)', 'execute')
    or has_function_privilege('anon', 'public.count_learning_funnel(text,text,text)', 'execute')
    or has_table_privilege('authenticated', 'private.learning_funnel_daily', 'insert, select, update')
    or has_table_privilege('anon', 'private.learning_funnel_daily', 'insert, select, update') then
    raise exception 'learner role has access to funnel storage';
  end if;
end;
$$;
