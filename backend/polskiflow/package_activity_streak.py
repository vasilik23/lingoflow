"""Week and streak for complete activity receipts from a single course."""
from datetime import timedelta

from django.utils.translation import get_language

from polskiflow.domain.progress import streak_with_weekly_freeze


_COPY = {
    "ru": ("Серия занятий", "дн. подряд", "День отдыха",
           "Засчитываются дни, когда ты завершал новые задания итальянского курса.",
           "За последние 7 дней: {count} дн. с занятиями"),
    "pl": ("Seria nauki", "dni z rzędu", "Dzień przerwy",
           "Liczą się dni, w których kończysz nowe zadania z kursu włoskiego.",
           "Ostatnie 7 dni: {count} dni z nauką"),
    "en": ("Study streak", "days in a row", "Rest day",
           "Days count when you complete new activities in the Italian course.",
           "Last 7 days: {count} active days"),
}


def activity_streak(completion_dates, today):
    days = {date for date in completion_dates if date is not None and date <= today}
    count, freeze = streak_with_weekly_freeze(list(days), today)
    week = [
        {"date": today - timedelta(days=offset), "is_today": offset == 0,
         "active": today - timedelta(days=offset) in days}
        for offset in range(6, -1, -1)
    ]
    return count, freeze, week


def italian_activity_streak(completion_dates, today):
    count, freeze, week = activity_streak(completion_dates, today)
    locale = (get_language() or "ru").split("-", 1)[0]
    title, unit, rest, help_text, recent = _COPY.get(locale, _COPY["en"])
    return {
        "title": title, "unit": unit, "rest": rest, "help_text": help_text,
        "count": count, "freeze": freeze, "week": week,
        "recent": recent.format(count=sum(day["active"] for day in week)),
    }


_KIND_LABELS = {
    "lesson": ("Уроки", "Lekcje", "Lessons"),
    "reading": ("Чтение", "Czytanie", "Reading"),
    "listening_gap": ("Аудирование", "Słuchanie", "Listening"),
    "listening": ("Аудирование", "Słuchanie", "Listening"),
    "phrase_builder": ("Сборка фразы", "Układanie zdań", "Sentence building"),
    "ordering": ("Сборка фразы", "Układanie zdań", "Sentence building"),
    "roleplay": ("Диалоги", "Dialogi", "Dialogues"),
    "dialogue": ("Диалоги", "Dialogi", "Dialogues"),
    "writing": ("Письмо", "Pisanie", "Writing"),
}


def monthly_activity_insights(completion_entries, today, *, locale="ru"):
    """Build 28-day summary, 14-day bar chart, and 30-day breakdown by practice kind."""
    items = [
        (item if isinstance(item, tuple) else (item, ""))
        for item in completion_entries
    ]
    valid = [(d, k) for d, k in items if d is not None and 0 <= (today - d).days < 30]
    dates_28 = [d for d, _ in valid if (today - d).days < 28]
    counts_14 = {}
    for d in dates_28:
        if (today - d).days < 14:
            counts_14[d] = counts_14.get(d, 0) + 1
    peak = max(counts_14.values(), default=0)
    activity = []
    for offset in range(13, -1, -1):
        day = today - timedelta(days=offset)
        count = counts_14.get(day, 0)
        activity.append({
            "date": day.strftime("%d.%m"),
            "count": count,
            "height": round(count * 100 / peak) if peak else 0,
        })
    lang_idx = {"ru": 0, "pl": 1, "en": 2}.get(locale, 0)
    by_label = {}
    for _, kind in valid:
        if kind and kind in _KIND_LABELS:
            label = _KIND_LABELS[kind][lang_idx]
            by_label[label] = by_label.get(label, 0) + 1
    total_30 = sum(by_label.values())
    breakdown = [
        {"label": label, "count": count, "share": round(count * 100 / total_30) if total_30 else 0}
        for label, count in sorted(by_label.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    return {
        "completed_28_days": len(dates_28),
        "active_28_days": len(set(dates_28)),
        "activity": activity,
        "breakdown": breakdown,
    }
