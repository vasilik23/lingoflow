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
