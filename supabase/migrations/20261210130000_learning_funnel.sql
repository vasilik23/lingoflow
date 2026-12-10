-- Aggregate events only. No account IDs, IP addresses, request URLs or text.
create table private.learning_funnel_daily (
  day date not null,
  event text not null check (event in ('today_open', 'day_two_open', 'lesson_open', 'lesson_complete', 'audio_play')),
  language text not null check (language in ('pl', 'es', 'all')),
  lesson text not null check (lesson = '' or lesson ~ '^[a-z0-9][a-z0-9-]{0,63}$'),
  total bigint not null check (total > 0),
  primary key (day, event, language, lesson),
  check ((event = 'day_two_open') = (language = 'all')),
  check ((event in ('today_open', 'day_two_open')) = (lesson = ''))
);

alter table private.learning_funnel_daily enable row level security;
revoke all on private.learning_funnel_daily from public, anon, authenticated;
grant usage on schema private to service_role;
grant select, insert, update on private.learning_funnel_daily to service_role;

create index profiles_funnel_first_activity on public.profiles (activity_tracking_started_at)
  where activity_tracking_started_at is not null;

create function public.count_learning_funnel(p_event text, p_language text, p_lesson text)
returns void language plpgsql security invoker
set search_path = ''
as $$
declare
  day_utc date := (pg_catalog.statement_timestamp() at time zone 'UTC')::date;
  midnight_utc timestamptz := day_utc::timestamp at time zone 'UTC';
  returned bigint;
begin
  if p_event = 'today_open' then
    -- Snapshot existing activity stamps, without reading or storing account IDs.
    select count(*) into returned from public.profiles p
    where p.activity_tracking_started_at >= midnight_utc - interval '24 hours'
      and p.activity_tracking_started_at < midnight_utc
      and p.last_request_at >= midnight_utc;
    if returned > 0 then
      insert into private.learning_funnel_daily as metric values (day_utc, 'day_two_open', 'all', '', returned)
      on conflict (day, event, language, lesson)
      do update set total = greatest(metric.total, excluded.total);
    end if;
  end if;
  if p_event not in ('today_open', 'lesson_open', 'lesson_complete', 'audio_play') then
    raise invalid_parameter_value using message = 'Invalid funnel event';
  end if;
  insert into private.learning_funnel_daily as metric values (day_utc, p_event, p_language, p_lesson, 1)
  on conflict (day, event, language, lesson) do update set total = metric.total + 1;
end;
$$;

revoke all on function public.count_learning_funnel(text, text, text) from public, anon, authenticated;
grant execute on function public.count_learning_funnel(text, text, text) to service_role;
notify pgrst, 'reload schema';
