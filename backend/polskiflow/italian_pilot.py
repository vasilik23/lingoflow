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
        "title": "Итальянский A1 · Пилот", "private": "Закрытый пилот",
        "start": "Начать пилот", "resume": "Продолжить", "tasks": "Задания", "progress": "Готово",
        "note": "Прогресс в пилоте сохраняется отдельно. Твой основной курс не переключается.",
        "home": "К заданиям пилота",
    },
    "pl": {
        "title": "Włoski A1 · Pilotaż", "private": "Zamknięty pilotaż",
        "start": "Zacznij pilotaż", "resume": "Kontynuuj", "tasks": "Zadania", "progress": "Ukończono",
        "note": "Postęp w pilotażu zapisuje się osobno. Twój główny kurs się nie zmienia.",
        "home": "Do zadań pilotażu",
    },
    "en": {
        "title": "Italian A1 · Pilot", "private": "Private pilot",
        "start": "Start pilot", "resume": "Continue", "tasks": "Activities", "progress": "Completed",
        "note": "Pilot progress is saved separately. Your main course stays the same.",
        "home": "Back to pilot activities",
    },
}


def italian_pilot_allowed(user) -> bool:
    if user is None or not settings.STUDY_ACCOUNT_SYNC_ENABLED:
        return False
    try:
        owner = UUID(settings.ITALIAN_PILOT_OWNER_ID.strip())
        return owner == UUID(user.id)
    except (AttributeError, TypeError, ValueError):
        return False


def italian_pilot_copy():
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    return _COPY.get(locale, _COPY["ru"])


@lru_cache(maxsize=1)
def italian_pilot_course():
    return load_package_course(_PACKAGE_PATH)
