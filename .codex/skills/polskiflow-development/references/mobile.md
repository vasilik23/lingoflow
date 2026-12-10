# Expo client

Read mobile/package.json, mobile/eas.json and docs/mobile-beta.md for current commands, build profiles and outstanding acceptance. Do not scaffold another Expo app or relink the project merely because onboarding suggests it.

Run npm run verify from mobile/ for relevant code changes; use the pinned EAS CLI from package scripts. Inspect profile, source commit, platform and environment before starting a cloud build. Separate public client configuration from server-only secrets; Groq keys never belong in mobile bundles.

A completed EAS build proves an artifact exists. Verify version/build number, bundle/package identity, profile and integrity before reporting delivery. Android physical install, iOS Simulator launch and signed physical iPhone acceptance are separate outcomes. A simulator artifact does not prove device signing or runtime behavior. Inspect current Xcode/cloud simulator availability rather than promising a launch.

Keep the device UI locale independent of the selected study course. When web and Expo share a learning rule, use the backend verdict through the existing API/auth client. Preserve session isolation, stale-response rejection, retryable saves and review idempotency. Check the scheduler that owns the flow before changing review behavior. See docs/mobile-review-reliability-2026-10-21.md for existing regression behavior.
