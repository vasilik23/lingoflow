---
name: polskiflow-git
description: Deliver LingoFlow changes through isolated branches, GitHub CI/PRs, ordered Supabase releases, exact-commit Vercel verification, and synchronized documentation.
---

# LingoFlow Git & Release Delivery

## Branching and batching (Vercel quota discipline)
- Check `git status --short --branch` and start from up-to-date `main` on a focused working branch (`fix/...`, `feat/...`, `docs/...`). Preserve any unrelated local changes.
- Group related edits into release-sized batches; avoid noisy intermediate pushes to preview-enabled branches to conserve Vercel deployment quota.
- Never commit secrets, `.env.local`, local SQLite DB changes, or browser session state. Review `git diff --stat` and `git diff --check` before committing.

## Ordered database releases
- Treat `supabase/migrations/` as immutable ordered production migrations.
- For DB-dependent features follow: **compatible migration → apply & verify RLS/grants → application release**.
- Never apply unverified content previews as migrations; obtain explicit user confirmation before pushing migrations to production Supabase (`supabase db push`).

## PR, CI, and production verification
1. Run the `$polskiflow-testing` baseline locally before opening a PR.
2. Create a concise PR (`gh pr create`) describing behavior, affected courses/surfaces, DB impact, and test evidence.
3. Require **all** GitHub CI checks (`Python/test`, `Python/beta-metrics-database`, and `Mobile`/`Operations` when triggered) plus `Vercel` Preview for the **exact candidate commit** to be green before merging.
4. Squash-merge (`gh pr merge <num> --squash --delete-branch`), update local `main` (`git checkout main && git pull --ff-only`), and verify the canonical production domain (`https://lingoflow-learn.vercel.app/health/` → `200` + changed-flow smoke).
5. If Vercel rejects a build due to quota, keep the live release running and wait for capacity instead of repeatedly pushing.

## Mandatory documentation sync (AGENTS.md)
Before merging every completed feature, content, or infrastructure run:
- Update `README.md` («Что уже работает» and «План работ») so it matches production reality.
- Record finished work in `docs/completed-work.md` (date, scope, verification, boundaries).
- Update `docs/human-checklist.md`, `docs/design-system.md`, or `docs/project-history.md` when affected.
