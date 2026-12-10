"""Opt-in web pilot, separate from the public and native course registry."""

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.utils.translation import get_language

from polskiflow.package_courses import load_package_course

ITALIAN_PILOT_ID = "it-pilot"
_PILOT_COOKIE = "web_italian_pilot"
_PILOT_COOKIE_AGE = 180 * 24 * 60 * 60
_PILOT_COOKIE_SALT = "lingoflow.web-italian-pilot"

_PACKAGE_PATH = Path(__file__).parent / "learning" / "course_packages" / "italian-pilot-a1.json"
_COPY = {
    "ru": {
        "title": "Итальянский A1 · Пилот", "badge": "Закрытый пилот",
        "start": "Начать пилот", "resume": "Продолжить", "tasks": "Задания", "progress": "Готово",
        "note": "Прогресс в пилоте сохраняется отдельно. Твой основной курс не переключается.",
        "home": "К заданиям пилота", "progress_empty": "Здесь появятся пройденные задания.",
    },
    "pl": {
        "title": "Włoski A1 · Pilotaż", "badge": "Zamknięty pilotaż",
        "start": "Zacznij pilotaż", "resume": "Kontynuuj", "tasks": "Zadania", "progress": "Ukończono",
        "note": "Postęp w pilotażu zapisuje się osobno. Twój główny kurs się nie zmienia.",
        "home": "Do zadań pilotażu", "progress_empty": "Tutaj pojawią się ukończone zadania.",
    },
    "en": {
        "title": "Italian A1 · Pilot", "badge": "Private pilot",
        "start": "Start pilot", "resume": "Continue", "tasks": "Activities", "progress": "Completed",
        "note": "Pilot progress is saved separately. Your main course stays the same.",
        "home": "Back to pilot activities", "progress_empty": "Finished activities will appear here.",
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


def italian_pilot_copy(*, selected=False):
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    copy = _COPY.get(locale, _COPY["ru"])

    badge, scope = _OPEN_LABELS.get(locale, _OPEN_LABELS["ru"])
    opened = settings.ITALIAN_PILOT_OPEN_TO_LEARNERS
    if not selected and not opened:
        return copy
    note = scope if selected else f"{scope} {copy['note']}"
    return {**copy, "badge": badge if opened else copy["badge"], "note": note}


def italian_web_selected(request):
    user = getattr(request, "supabase_user", None)
    if not italian_pilot_allowed(user):
        return False
    return request.get_signed_cookie(
        _PILOT_COOKIE, default="", salt=_PILOT_COOKIE_SALT, max_age=_PILOT_COOKIE_AGE,
    ) == user.id


def select_italian_web(response, user):
    # The browser preference must never overwrite the native PL/ES account preference.
    response.set_signed_cookie(
        _PILOT_COOKIE, user.id, salt=_PILOT_COOKIE_SALT, max_age=_PILOT_COOKIE_AGE,
        secure=settings.AUTH_COOKIE_SECURE, httponly=True, samesite="Lax", path="/",
    )


def clear_italian_web(response, request):
    if _PILOT_COOKIE in request.COOKIES:
        response.delete_cookie(_PILOT_COOKIE, path="/", samesite="Lax")


@lru_cache(maxsize=1)
def italian_pilot_course():
    return load_package_course(_PACKAGE_PATH)
