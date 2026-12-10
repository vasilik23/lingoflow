# Synthetic evaluation procedure

## Establish the run

Inspect backend/polskiflow/ai_writing.py, ops/fixtures/writing-quality-v1.json, the current saved baseline linked from README and ops/writing-quality.mjs. Capture exact prompt/code/model/parameters, language, case and trial. Use current repo settings rather than copying a historic model identifier or quota date from a skill.

For live calls inspect the existing quota read-only first. The current storage is private.api_mutation_buckets, action ai_writing; writing and speech share the account window. Discover any changed schema in migrations before SQL. Summarize attempts/window without user IDs. Failures count. No automatic retries; decide explicitly whether a new attempt is useful and available.

Use the signed task and explicit consent through the normal application path. Capture status, latency and draft preservation. Runtime logs may contain only a safe category/numeric provider status. An app 503 caused by provider 400 gives no linguistic result; do not invent its cause or log the provider body to diagnose it.

## Compare results

Use node ops/writing-quality.mjs <synthetic-capture.json> for saved successful responses. Exit 1 means findings or incomplete coverage, not a broken tool; exit 2 means invalid input. Preserve original responses, distinguish source capture from a later evaluator replay, and do not count repeated trials as new text/language coverage.

The dataset covers error/clean pairs across RU/PL/EN. Inspect required edits, invented/unchanged or conflicting edits, clean controls, protected correct phrases inside erroneous drafts, terminology, every criterion's feedback, next_step and score consistency. Automatic flags are review prompts, not complete linguistic verdicts. Use $polskiflow-material-research for uncertain Polish claims. Do not encode a hard-coded production correction merely to pass one fixture.

Compare each proposed correction with the grammatical rule given in its explanation, criteria and next step. A correct replacement paired with contradictory advice is a failed control, even if the automatic evaluator passes. Record the contradictory fields and the applicable rule in the evidence.

A baseline assembled over several dates is not a contemporaneous A/B experiment. A single successful case does not establish reliability. Keep failed requests separate from successful captured reviews and report the true denominator.

## Candidate lifecycle

Verify protected Preview access with Vercel's supported authenticated path; do not disable protection. Reuse an authorized branch-scoped key through metadata operations where possible without decrypting it. Record its branch scope and keep Production configuration intact.

When a candidate is rejected, close its draft without merge, disable its branch flag and rebuild the branch alias. Verify the new deployment's disabled UI in a browser. Old immutable Preview URLs can retain old env snapshots: disabling/rebuilding an alias does not disable every prior URL. Record that limitation; use an authorized deployment cleanup if needed, never claim all old URLs are disabled.

Keep durable outcome and next action in README plus a dated report. Never rely on a /private/tmp capture as the only durable record: it may be removed. Commit only reviewed synthetic artifacts free of credentials/account data; learner text and browser state stay private.
