---
name: lingoflow-ai-evaluation
description: Evaluate LingoFlow AI writing and speech prompts, provider failures, feedback quality, and unit economics using synthetic controls and the opt-in quota path.
---

# LingoFlow AI Evaluation

Read `README.md`'s current AI status, `backend/polskiflow/ai_writing.py`, `ai_speaking.py`, and [evaluation procedure](references/evaluation.md) before running live evaluations or changing prompts/models.

## Quality and safety rules
- **Runtime success != pedagogical quality:** HTTP 200, valid JSON, and green tests do not prove accurate grammar feedback, honest CEFR rubrics, or correct explanation language. Inspect full advice for false positives, hallucinated errors, and meaning distortion.
- **Current stack:** Writing uses Groq (`openai/gpt-oss-120b`), Speaking transcription uses Groq (`whisper-large-v3-turbo`), currently scoped to Polish (`language="pl"`). Before advertising AI feedback for ES/EN/IT on `/pricing/`, implement and evaluate language-specific prompts and controls.
- **Opt-in & quota discipline:** Use original synthetic inputs through the authorized QA account, explicit consent checkbox, and quota-counted flow (`consume_api_mutation` / `ai_writing` quota). Never bypass limits via direct provider calls or counter resets.
- **Stop-on-harmful-defect:** Start with a known failure case and a clean control. Disqualify a prompt candidate immediately on a confirmed harmful correction or meaning distortion; classify provider 5xx/timeout errors separately.
- **Unit economics & abuse protection:** Track token budget (`max_completion_tokens`, `reasoning_effort`), audio size limits (2 MB), per-account daily/monthly caps, and global circuit breakers. Ensure provider/validation failures do not silently burn a paying user's quota without recovery.
- **Isolation & evidence:** Keep experimental prompt candidates on isolated Preview branches until explicitly accepted (`quality_accepted=true`). Publish only sanitized evidence; never commit raw learner text or API keys.
