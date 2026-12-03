---
name: polskiflow-git
description: Deliver LingoFlow changes through isolated branches, GitHub CI/PRs, ordered database releases and exact-commit Vercel verification.
---

# LingoFlow delivery

- Inspect status and fetch current main. Preserve the user's branch and dirty files; use a clean isolated worktree for a coherent change. Do not stage the whole root checkout. Temporary worktrees can expire: verify .git/registration before reuse, create a fresh checkout from refs when needed, and do not prune other worktrees.
- Review staged paths/diff for secrets, browser state, local DBs and unrelated work. Use $polskiflow-testing for the required release baseline; record actual commands/results, not remembered test totals.
- Create a focused PR with final behavior, evidence and DB impact. Use structured body arguments or --body-file. Wait for relevant GitHub CI and Vercel Preview; if checks are missing, inspect workflow path filters/events rather than claiming success. After repeated GraphQL timeouts, a GitHub REST call is a valid fallback; verify state before repeating a mutation.
- Honor existing session publication authorization. Keep experimental AI candidates in draft and out of main until evaluated; general publish permission does not convert an unaccepted candidate into a release.
- For database-dependent changes follow compatible migration → assertions → application release. Content preview/receipt generation alone does not authorize or prove production application.
- After merge verify Vercel team/project/environment, exact full commit SHA, READY and canonical alias. If Git integration did not create a deployment, inspect first; deploy the intended exact SHA only within authorized scope. A previous green deployment is insufficient.
- Smoke the affected flow and scan deployment-scoped error/fatal logs. Prefer connected Vercel/Supabase tools and return selected fields. Use Vercel's protected-deployment skill for protected URLs; preserve protection and keep temporary tokens out of logs.
- Sync an isolated main checkout. Never reset the user's working branch; mirror files only if they still match the known pre-change base, otherwise leave them intact and report the difference.

README is the single future-work plan. Record durable results in linked reports; do not put changing dates, quota counters or commit IDs into skills.
