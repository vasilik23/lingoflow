-- Run as the database operator; all fixtures and users are rolled back.
begin;
insert into auth.users(id) values
 ('c47c7a48-c009-43c9-9709-63b5c56edc11'),
 ('c47c7a48-c009-43c9-9709-63b5c56edc22');

set local role service_role;
insert into public.checkpoint_completions values
 ('c47c7a48-c009-43c9-9709-63b5c56edc11','es','A1','common',date '2026-12-10'),
 ('c47c7a48-c009-43c9-9709-63b5c56edc11','pl','A1','common',date '2026-12-11'),
 ('c47c7a48-c009-43c9-9709-63b5c56edc22','es','A1','common',date '2026-12-12');
insert into public.checkpoint_completions values
 ('c47c7a48-c009-43c9-9709-63b5c56edc11','es','A1','common',date '2026-12-15')
on conflict(user_id,course_id,level,unit_id) do nothing;
do $$ begin
  begin
    insert into public.checkpoint_completions values
      ('c47c7a48-c009-43c9-9709-63b5c56edc11','es','C2','common',date '2026-12-10');
    raise exception 'Unsupported course-level pair accepted';
  exception when check_violation then null; end;
end $$;

set local role authenticated;
select set_config('request.jwt.claim.sub','c47c7a48-c009-43c9-9709-63b5c56edc11',true);
do $$ begin
  if (select count(*) from public.checkpoint_completions) <> 2 then
    raise exception 'Owner read leaked another account or one course overwrote another';
  end if;
  if (select completed_on from public.checkpoint_completions where course_id='es') <> date '2026-12-10' then
    raise exception 'Repeat changed the first completion date';
  end if;
  begin
    insert into public.checkpoint_completions values
      ('c47c7a48-c009-43c9-9709-63b5c56edc11','es','B1','fake',date '2026-12-09');
    raise exception 'Learner forged an own badge';
  exception when insufficient_privilege then null; end;
  begin
    update public.checkpoint_completions set completed_on=date '2026-12-09';
    raise exception 'Learner rewrote a badge';
  exception when insufficient_privilege then null; end;
end $$;
select set_config('request.jwt.claim.sub','c47c7a48-c009-43c9-9709-63b5c56edc22',true);
do $$ begin
  if (select completed_on from public.checkpoint_completions) <> date '2026-12-12' then
    raise exception 'Second learner did not see only their own badge';
  end if;
end $$;

set local role anon;
do $$ begin
  begin
    perform * from public.checkpoint_completions;
    raise exception 'Anonymous read allowed';
  exception when insufficient_privilege then null; end;
end $$;
reset role;
delete from auth.users where id='c47c7a48-c009-43c9-9709-63b5c56edc11';
do $$ begin
  if (select count(*) from public.checkpoint_completions) <> 1 then
    raise exception 'Account deletion did not cascade or erased another learner';
  end if;
end $$;
rollback;
