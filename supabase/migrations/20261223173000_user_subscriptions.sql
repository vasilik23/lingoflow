-- User subscription state for Free vs Pro access (updated server-side via billing webhooks).

create table if not exists public.user_subscriptions (
    user_id uuid primary key references auth.users(id) on delete cascade,
    plan text not null default 'free' check (plan in ('free', 'pro')),
    status text not null default 'inactive' check (status in ('inactive', 'active', 'trialing', 'past_due', 'canceled')),
    provider text not null default 'stripe' check (provider in ('stripe', 'paddle', 'lemonsqueezy')),
    provider_customer_id text,
    provider_subscription_id text unique,
    current_period_end timestamptz,
    updated_at timestamptz not null default now()
);

alter table public.user_subscriptions enable row level security;

drop policy if exists "Users can read own subscription" on public.user_subscriptions;
create policy "Users can read own subscription"
    on public.user_subscriptions
    for select
    to authenticated
    using (auth.uid() = user_id);

revoke all on table public.user_subscriptions from anon, authenticated;
grant select on table public.user_subscriptions to authenticated;
grant all on table public.user_subscriptions to service_role;
