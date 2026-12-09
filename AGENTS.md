# LingoFlow development rules

- The production application is Python/Django in `backend/`.
- Keep secrets out of Git; use local environment files and Vercel environment variables.
- Run Django tests, system checks, and the migration drift check before publishing changes.
- Treat `supabase/migrations/` as ordered production database changes; review RLS and grants for every new user-facing table.
- After every completed feature, content, or infrastructure run, update `README.md` («Что уже работает» and «План работ») to reflect current production reality, move finished work into `docs/completed-work.md` (with date, scope, and verification), and update `docs/human-checklist.md` or `docs/project-history.md` when affected.
