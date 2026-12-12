"""One optional, delayed scenario derived from existing completion records."""
from datetime import date

from django.urls import reverse

PRACTICAL_LEVELS = {"A2", "B1"}
POLISH_SCENARIOS = frozenset({
    "a2-paczka-reading-check", "a2-swiatlo-reading-check",
    "b1trip-reading-check", "b1work-reading-check",
})
LABELS = {
    "ru": ("Вернуться к ситуации", "Необязательно"),
    "pl": ("Wróć do sytuacji", "Opcjonalnie"),
    "en": ("Revisit the scenario", "Optional"),
}


def in_repeat_window(today, completed_on):
    """Offer the first follow-up a few days later, not indefinitely."""
    return completed_on is not None and 3 <= (today - completed_on).days <= 7


def scenario_link(title, url, level, locale):
    label, optional = LABELS.get(locale, LABELS["ru"])
    return {"title": title, "url": url, "level": level, "label": label, "optional": optional}


def polish_repeat(dashboard, lesson_map, *, today, locale, exclude=()):
    if not dashboard.available or dashboard.level not in PRACTICAL_LEVELS:
        return None
    latest = {}
    for row in dashboard.recent_completion_results:
        key = row.get("lesson_id")
        if key not in POLISH_SCENARIOS:
            continue
        try:
            completed_on = date.fromisoformat(row.get("plan_date"))
        except (TypeError, ValueError):
            continue
        if completed_on <= today and (key not in latest or completed_on > latest[key]):
            latest[key] = completed_on
    candidates = []
    for key, completed_on in latest.items():
        lesson = lesson_map.get(key)
        if not lesson or lesson.get("level") != dashboard.level or not in_repeat_window(today, completed_on):
            continue
        url = reverse("lesson", args=[key])
        if url not in exclude:
            candidates.append((completed_on, key, url, lesson))
    if not candidates:
        return None
    _, _, url, lesson = min(candidates)
    return scenario_link(lesson["title"], url, dashboard.level, locale)
