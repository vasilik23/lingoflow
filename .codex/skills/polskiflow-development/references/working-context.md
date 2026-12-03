# Working context with bounded reads

1. Start with `node ops/project-status.mjs` from the checkout. Its `localOriginMain` is a cached ref. If `next` is empty or the task names another area, read the relevant README rows directly. Open the latest linked report only for that direction. Do not reread the full project history on every continuation.
2. Load only applicable skills; read each once unless it changes. Use focused rg/file reads and print file/line references before expanding a search.
3. Filter tool discovery by exact service/action; do not print ALL_TOOLS or whole tool catalogs. Extract only required fields from provider responses before returning them to model context. A decryption=false response may still contain ordinary env values: omit every value except an explicitly needed nonsecret flag.
4. Save full routine test/build logs outside Git and return exit status, test count, failures and the log path. Inspect full output only to investigate a failure. Keep required release gates; saving tokens is not permission to skip them.
5. Save reusable deterministic workflows as scripts only when repetition justifies it. Do not rewrite a large browser harness inline for each case. Keep credentials and browser state out of scripts, reports and snapshots.
6. For a handoff record objective, durable branch/commit or PR, completed checks, actual blocker and next action. Skills hold stable rules; README holds future work; dated reports hold evidence. Avoid three copies of status.
7. /private/tmp worktrees and artifacts may be cleaned between sessions. Check existence and Git registration before reuse; recover from committed refs into a fresh worktree. Never prune/reset another checkout to repair a missing temporary one.
