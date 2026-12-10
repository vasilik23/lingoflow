-- Extends beta_metrics_fixture.sql only on disposable CI PostgreSQL.
create table public.profiles(id uuid primary key, activity_tracking_started_at timestamptz, last_request_at timestamptz);
grant select on public.profiles to service_role;
insert into public.profiles values (
  '00000000-0000-4000-8000-000000000001',
  (((now() at time zone 'UTC')::date - 1)::timestamp at time zone 'UTC') + interval '12 hours',
  now()
);
