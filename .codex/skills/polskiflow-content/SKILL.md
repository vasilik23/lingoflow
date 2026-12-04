---
name: polskiflow-content
description: Create, revise and release complete LingoFlow Polish-learning topics through the reviewed content workflow, Django seeds and Supabase migrations.
---

# LingoFlow content

- Read only the target section in docs/content-roadmap.md, relevant docs/content-sources.md entries and docs/content-workflow.md for the operation. Use $polskiflow-material-research for external foundations.
- New vertical topics normally include 12–20 active units, two card sets, concise grammar, explained exercises, level-appropriate reading/glossary and a final quiz. For edits preserve the existing topic structure unless the request changes scope.
- Use natural Polish, contextual support in RU/PL/EN where required, unambiguous answers and teaching explanations. A-level reading should be mostly known or inferable; genre/register/argumentation demands progress by level. CEFR levels are curriculum targets, not certification.
- Preserve original origin/created_for/verified_at metadata; external items need verified attribution/license. Do not replace per-item provenance with blanket metadata.
- Use the existing content_workflow preview, resolutions, paired migration preview and verified promotion receipt described in docs/content-workflow.md. Keep preview, editorial approval, receipt verification and actual DB application distinct.
- Before promotion check production drift and lossless round trips: grammar heading/text pairs, per-card metadata/order, reading glossary normalization, stable question IDs and existing card links. See docs/a1-promotion-preview-2026-11-09.md for the demonstrated zero-delta case. If final content delta is zero, do not rewrite production data.
- Content changes use ordered Django and Supabase migrations with safe reruns and a tested rollback where applicable. Verify counts, IDs, ordering, metadata, glossary, routes and RLS/grants before authorized application.

Use $polskiflow-testing and $polskiflow-git for verification and release. Acceptance of a topic choice is not proof that a production promotion ran.
