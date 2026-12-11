-- Admit the Italian web course without changing the existing RPC or grants.
alter table private.learning_funnel_daily
  drop constraint learning_funnel_daily_language_check,
  add constraint learning_funnel_daily_language_check
    check (language in ('pl', 'es', 'it-pilot', 'all'));
