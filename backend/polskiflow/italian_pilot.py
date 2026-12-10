"""Opt-in web pilot, separate from the public and native course registry."""

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.utils.translation import get_language

from polskiflow.package_courses import load_package_course

_PACKAGE_PATH = Path(__file__).parent / "learning" / "course_packages" / "italian-pilot-a1.json"
_COPY = {
    "ru": {
        "title": "Итальянский A1 · Пилот", "badge": "Закрытый пилот",
        "start": "Начать пилот", "resume": "Продолжить", "tasks": "Задания", "progress": "Готово",
        "note": "Прогресс в пилоте сохраняется отдельно. Твой основной курс не переключается.",
        "home": "К заданиям пилота",
    },
    "pl": {
        "title": "Włoski A1 · Pilotaż", "badge": "Zamknięty pilotaż",
        "start": "Zacznij pilotaż", "resume": "Kontynuuj", "tasks": "Zadania", "progress": "Ukończono",
        "note": "Postęp w pilotażu zapisuje się osobno. Twój główny kurs się nie zmienia.",
        "home": "Do zadań pilotażu",
    },
    "en": {
        "title": "Italian A1 · Pilot", "badge": "Private pilot",
        "start": "Start pilot", "resume": "Continue", "tasks": "Activities", "progress": "Completed",
        "note": "Pilot progress is saved separately. Your main course stays the same.",
        "home": "Back to pilot activities",
    },
}


_OPEN_LABELS = {
    "ru": ("Ранний доступ", "Это пробный набор, а не полный курс A1."),
    "pl": ("Wczesny dostęp", "To zestaw próbny, nie pełny kurs A1."),
    "en": ("Early access", "This is a trial set, not a full A1 course."),
}


def italian_pilot_allowed(user) -> bool:
    if user is None or not (settings.STUDY_ACCOUNT_SYNC_ENABLED and settings.STUDY_LANGUAGE_SWITCH_ENABLED):
        return False
    try:
        account = UUID(user.id)
        if settings.ITALIAN_PILOT_OPEN_TO_LEARNERS:
            return True
        return account == UUID(settings.ITALIAN_PILOT_OWNER_ID.strip())
    except (AttributeError, TypeError, ValueError):
        return False


def italian_pilot_copy():
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    copy = _COPY.get(locale, _COPY["ru"])
    if not settings.ITALIAN_PILOT_OPEN_TO_LEARNERS:
        return copy
    badge, scope = _OPEN_LABELS.get(locale, _OPEN_LABELS["ru"])
    return {**copy, "badge": badge, "note": f"{scope} {copy['note']}"}


@lru_cache(maxsize=1)
def italian_pilot_course():
    return load_package_course(_PACKAGE_PATH)
