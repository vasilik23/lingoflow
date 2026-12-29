---
name: lingoflow-design-system
description: Maintain LingoFlow's Apple Books-inspired visual system (Honey Sand light and Warm Sand OLED dark), WCAG 2.2 AA contrast, touch targets, and component consistency.
---

# LingoFlow Design System

Source of truth: `backend/polskiflow/learning/static/polskiflow/app.css` and `docs/design-system.md`.

## Color palette tokens (never hardcode hex in components)
- **Light theme — Honey Sand:**
  - `--bg: #F5F4F0`, `--surface: #FFFFFF`, `--surface-soft: var(--bg)`, `--line: #E6E2DA`
  - `--text: #1C1C1E`, `--muted: #636366`, `--primary: #1C1C1E`, `--on-action: #FFFFFF`, `--action-hover: #2C2C2E`
  - `--primary-soft: #F7EBDA`, `--primary-dark: #8A5319`, `--focus: #A66521`, `--warning: #8A5319`, `--warning-soft: #F7EBDA`
  - `--green: #1E7A34`, `--green-soft: #E9F7EC`, `--red: #C81E1E`, `--red-soft: #FDEBED`, `--control-border: #7C7C82`
- **Dark theme — Warm Sand OLED:**
  - `--bg: #000000`, `--surface: #1C1C1E`, `--surface-soft: #2C2C2E`, `--line: #2C2C2E`
  - `--text: #F2F2F7`, `--muted: #98989F`, `--primary: #FFFFFF`, `--on-action: #000000`, `--action-hover: #E5E5EA`
  - `--primary-soft: #25211B`, `--primary-dark: #C8B294`, `--focus: #B89F7D`, `--warning: #C8B294`, `--warning-soft: #25211B`
  - `--green: #30D158`, `--green-soft: #142B1B`, `--red: #FF6961`, `--red-soft: #301717`, `--control-border: #7C7C82`
- **Chrome glass tokens (`--chrome-*`)** must stay warm-neutral (matching `#F5F4F0`/`#1C1C1E` and sand accents), never cold blue-indigo.
- **Dark OLED rule:** never paint large hero surfaces (like `.auth-hero`) with `background: var(--primary)` because `--primary` is `#FFFFFF` in dark mode.

## Contrast, specificity, and accessibility (WCAG 2.2 AA)
- **Minimum contrast:** `>= 4.5:1` for normal text, `>= 3:1` for UI controls/borders. Verify via `backend/polskiflow/test_theme_palette.py`.
- **Specificity hazard:** never place `:hover:not(:disabled)` outside `:where(...)` on generic `button` rules — it creates `(0,2,0)` specificity and overwrites light-surface buttons (`.reader-word`, `.pair-tile`, `.intro-quiz-option`, `.bookmark-button`, `.auth-locale-switch button`) with `--action-hover`, collapsing contrast to ~1.2:1.
- **Touch targets:** every interactive control (`button`, tab link, pill, radio card, icon button) must have `min-height: var(--button-height)` (`2.75rem` = 44px).
- **Minimum typography:** avoid readable body/label text below `0.75rem` (12px); never drop disabled readable tokens to `opacity: .35` (use muted surface + dashed border).
- **Semantic feedback contract:**
  - Correct: always `--green` + `--green-soft` + `✓` marker (never `--primary-soft`).
  - Incorrect: always `--red` + `--red-soft` + `×` marker.
  - Retry/Warning: always `--warning` + `--warning-soft` (never undefined `--amber-soft`).
  - Selected: `--primary-soft` background + `--text` foreground + `--primary` border/inset ring.

## Layout & responsive discipline
- Check `320px`, `390px`, `768px`, `1024px`, and `1363px` widths in both light and dark themes.
- Sticky bars (`.form-sticky-submit`) must anchor to `var(--app-dock-height, 5rem)` + `env(safe-area-inset-bottom)` so mobile navigation never obscures submit CTAs.
- Full-width tab switchers (`.practice-section-nav`, `.learning-section-nav`, `.help-section-nav`, `.course-mode-tabs`) use `width: 100%; max-width: none;`.
- Prefer SVG icons from `templates/components/icon.html` over raw Unicode glyphs (`▶`, `★`, `☆`).
