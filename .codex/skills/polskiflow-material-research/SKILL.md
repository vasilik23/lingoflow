---
name: polskiflow-material-research
description: Verify linguistic facts, CEFR foundations, natural RU/PL/EN translations, and reuse rights for LingoFlow course material across PL, ES, EN, and IT.
---

# LingoFlow Material Research

- Read relevant entries in `docs/content-sources.md` and target course data before editing.
- **Primary sources for all 4 study languages (`pl`, `es`, `en`, `it`):**
  - Polish: WSJP, SJP PWN, Rada Języka Polskiego, official B1 certification guidelines.
  - Spanish: RAE (DLE / DPD), Instituto Cervantes PCIC (record region/register when it affects acceptability).
  - English: Oxford/Cambridge/Merriam-Webster learners' dictionaries, British Council / CEFR descriptors.
  - Italian: Treccani, Accademia della Crusca, CILS/CELI CEFR descriptors.
- **Full-context grammar and translation verification:**
  - Verify complete constructions in context (government, aspect, collocations, register), not isolated headwords.
  - Never allow raw machine translation in `django.po` or Matching Pairs (e.g., avoid false-friend literalisms like `отсылать к → send off` instead of `refer to`, or `Записать ответ → Write down the answer` instead of `Record answer`).
  - Separate grammatical errors from stylistic preferences in Spot the Error drills; accept valid alternatives and explain nuances.
- **Copyright and provenance:**
  - Prefer original LingoFlow material. For external reuse record item, author, exact URL, retrieval date, license, and permitted adaptations in `docs/content-sources.md` before publication.
  - Reject unclear licenses and NC/ND material unless explicitly approved by the maintainer. Do not copy copyrighted definitions or corpus sentences.
- Return a compact packet: learning goal, verified linguistic facts, provenance, reuse decision, and unresolved questions.
