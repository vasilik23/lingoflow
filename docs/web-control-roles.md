# Web controls: five roles

Use the same control for the same job. A guest lesson, an exercise and account deletion should not resemble each other just to make the screens uniform.

| Role | Markup and existing styles | Reference |
| --- | --- | --- |
| Primary | Button for submit or real action; `a.primary-button` for the one recommended destination. Use the filled `--action` / `--on-action` style. | Practice recommendation, submit a lesson answer |
| Secondary | `.compact-button.secondary` or `button.secondary` with the surface and control border. Use for alternative actions; do not make every card a filled button. | Open full deck, retry an attempt |
| Navigation link | An actual `<a href>` whose visible text is its accessible name. Use the text or card treatment, and `aria-describedby` for supporting copy instead of cramming it into the name. An icon-only link needs a name. | Spanish reading title (card-sized hit area), brand home link |
| Answer option | A labeled native radio for single choice, or a button for immediate grading. Keep the answer itself visible and put feedback in text as well as color. | Spanish placement and text comprehension |
| Dangerous | Neutral/red-outline `.danger-soft` for opening the explanation; filled `.danger-button` only at final confirmation. Never style logout or a routine back link as destructive. | Account deletion confirmation |

Shared action buttons use `--button-height` (2.75rem minimum), `--button-padding`, `--button-font-size` and `--button-radius`. Allow multiline names at narrow widths. Keep the existing 3px `--focus` ring; for a stretched card link outline the actual hit area. Keep visible and accessible names in sync across interface languages. Put deliberate extra spacing only between distinct groups, not between equivalent controls.

For review: exercise the native controls at 320, 390 and desktop widths in light and dark themes. Check keyboard order, 200% text resizing separately, success/error colors and the visible title used for a voice command. Automated checks and Chromium accessibility output help identify problems but do not replace VoiceOver or a physical-phone check.
