---
name: lingoflow-ai-evaluation
description: Evaluate LingoFlow AI writing or speech prompts, provider failures and feedback quality using synthetic controls and the existing opt-in quota path.
---

# LingoFlow AI evaluation

Read README's current AI row and its latest linked report. Read [evaluation procedure](references/evaluation.md) for live calls or prompt comparisons. Do not resume an old dated quota counter as current state.

- HTTP success, valid JSON and a passing test suite do not prove correct grammar, scoring or explanation language. Review the complete advice and false positives.
- Use original synthetic inputs and the existing authorized QA account, consent and quota-counted application flow. Never bypass a limit with a direct provider call, another account or a counter reset.
- Keep prompt candidates in isolated protected Preview branches until accepted. Existing Production availability is not candidate acceptance. Maintain branch-scoped secrets without exposing values; check exact deployment SHA and feature state.
- Begin with the known failure and its clean control. Stop a candidate on a confirmed harmful correction/advice; classify provider failures separately. Do not spend the whole matrix after a disqualifying result.
- Publish only sanitized evidence and actual coverage. Preserve captured baseline answers and historical reports. Keep quality_accepted=false unless the agreed substantive acceptance has actually occurred.
