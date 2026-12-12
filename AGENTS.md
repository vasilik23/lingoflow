# LingoFlow development rules

- The production application is Python/Django in `backend/`.
- Keep secrets out of Git; use local environment files and Vercel environment variables.
- Run Django tests, system checks, and the migration drift check before publishing changes.
- Treat `supabase/migrations/` as ordered production database changes; review RLS and grants for every new user-facing table.
- After every completed feature, content, or infrastructure run, update `README.md` («Что уже работает» and «План работ») to reflect current production reality, move finished work into `docs/completed-work.md` (with date, scope, and verification), and update `docs/human-checklist.md` or `docs/project-history.md` when affected.

## Release cadence and Vercel quota

- Run the applicable GitHub CI checks on every PR revision. Keep edits on a working branch and group related changes into a release-sized batch.
- Build a Vercel Preview for the exact release-candidate commit, not for each work-in-progress revision. If those branches already build automatically, avoid intermediate pushes to preview-enabled branches. Any change to automatic deployment rules is separate from this guideline.
- Before merging to `main`, require green CI and verify the Preview for that exact commit. If the candidate changes, verify the new commit. After merge, check that the canonical production domain serves the expected deployment and run a smoke check.
- When Vercel rejects a build due to quota, keep the current release live and wait for capacity instead of repeatedly rebuilding. A custom domain does not change the quota. Vercel's Ignored Build Step can still consume deployment quota; it is not a quota-saving substitute for preventing a deployment from being created. See the [Git configuration](https://vercel.com/docs/project-configuration/git-configuration) and [project settings](https://vercel.com/docs/project-configuration/project-settings).
