-- Extends beta_metrics_fixture.sql + checkpoint_completions_fixture.sql for RLS SQL tests in CI.
alter table auth.users add column if not exists email text;
create table if not exists public.topics (id text primary key);
