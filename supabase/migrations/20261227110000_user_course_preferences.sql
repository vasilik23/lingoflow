-- Unified per-course level preferences synced across devices (ARCH-03).
create table if not exists public.user_course_preferences (
    user_id uuid not null references auth.users(id) on delete cascade,
    course_id text not null check (course_id ~ '^[a-z]{2,3}(-[a-z0-9]{2,8}){0,2}$'),
    level text not null check (level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')),
    updated_at timestamptz not null default now(),
    primary key (user_id, course_id)
);

alter table public.user_course_preferences enable row level security;

drop policy if exists "Users can manage own course preferences" on public.user_course_preferences;
create policy "Users can manage own course preferences"
    on public.user_course_preferences
    for all
    to authenticated
    using (auth.uid() = user_id)
    with check (auth.uid() = user_id);

revoke all on table public.user_course_preferences from public, anon, authenticated;
grant select, insert, update, delete on table public.user_course_preferences to authenticated;
grant all on table public.user_course_preferences to service_role;

notify pgrst, 'reload schema';
