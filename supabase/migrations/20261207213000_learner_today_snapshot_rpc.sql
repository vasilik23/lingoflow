-- Single-RPC snapshot for the authenticated Today screen ("Сегодня").
-- Replaces 5 independent PostgREST round-trips (profiles, lesson_completions,
-- personal_words, lesson_drafts, learner_mistakes) with one RLS-enforced call.

create or replace function public.learner_today_snapshot()
returns jsonb
language plpgsql
stable
security invoker
set search_path = public
as $$
declare
  owner_id uuid := auth.uid();
begin
  if owner_id is null then
    raise insufficient_privilege using message = 'Authenticated learner required';
  end if;

  return jsonb_build_object(
    'profile', (
      select jsonb_build_object(
        'display_name', p.display_name,
        'level', p.level,
        'daily_goal_lessons', p.daily_goal_lessons,
        'daily_goal_minutes', p.daily_goal_minutes
      )
      from public.profiles p
      where p.id = owner_id
      limit 1
    ),
    'completions', coalesce((
      select jsonb_agg(row_data)
      from (
        select jsonb_build_object(
          'lesson_id', c.lesson_id,
          'plan_date', to_char(c.plan_date, 'YYYY-MM-DD'),
          'cards_total', c.cards_total,
          'cards_known', c.cards_known
        ) as row_data
        from public.lesson_completions c
        where c.user_id = owner_id
        order by c.plan_date desc
        limit 1500
      ) sub
    ), '[]'::jsonb),
    'personal_words', coalesce((
      select jsonb_agg(row_data)
      from (
        select jsonb_build_object(
          'id', w.id,
          'word', w.word,
          'translation', w.translation,
          'context', w.context,
          'source_text_id', w.source_text_id,
          'created_at', w.created_at,
          'ease_factor', w.ease_factor,
          'interval_days', w.interval_days,
          'repetitions', w.repetitions,
          'next_review_date', case
            when w.next_review_date is not null then to_char(w.next_review_date, 'YYYY-MM-DD')
            else null
          end,
          'last_reviewed_at', w.last_reviewed_at
        ) as row_data
        from public.personal_words w
        where w.user_id = owner_id
        order by w.created_at desc
        limit 500
      ) sub
    ), '[]'::jsonb),
    'latest_draft', (
      select jsonb_build_object(
        'lesson_id', d.lesson_id,
        'lesson_kind', d.lesson_kind,
        'step_index', d.step_index,
        'score', d.score,
        'updated_at', d.updated_at
      )
      from public.lesson_drafts d
      where d.user_id = owner_id
      order by d.updated_at desc
      limit 1
    ),
    'mistakes', coalesce((
      select jsonb_agg(row_data)
      from (
        select jsonb_build_object(
          'lesson_id', m.lesson_id,
          'question_position', m.question_position,
          'last_wrong_at', m.last_wrong_at
        ) as row_data
        from public.learner_mistakes m
        where m.user_id = owner_id
        order by m.last_wrong_at desc
        limit 200
      ) sub
    ), '[]'::jsonb)
  );
end;
$$;

revoke all on function public.learner_today_snapshot()
  from public, anon, authenticated;
grant execute on function public.learner_today_snapshot()
  to authenticated;

notify pgrst, 'reload schema';
