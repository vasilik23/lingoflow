"""Authenticated web study mode. Preference is independent of interface locale."""

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.cache import add_never_cache_headers
from django.utils.translation import get_language

from polskiflow.study_languages import study_languages_context

PREFERENCE_COPY = {
    "ru": {
        "heading": "Язык обучения", "save": "Сохранить выбор",
        "hint": "Смена курса не меняет язык меню и не удаляет прогресс.",
        "invalid": "Выбери доступный язык.", "error": "Не удалось сохранить выбор. Попробуй ещё раз.",
        "open_lesson": "Открыть урок", "open_review": "Открыть повторение",
        "pilot": "Пока доступен один пробный урок A1: заказать в кафе.",
        "review": "Повтори фразу, которую сохранил в испанском уроке.",
        "today": "Сегодня", "learn": "Учиться", "practice": "Практика",
    },
    "pl": {
        "heading": "Język nauki", "save": "Zapisz wybór",
        "hint": "Zmiana kursu nie zmienia języka menu ani nie usuwa postępów.",
        "invalid": "Wybierz dostępny język.", "error": "Nie udało się zapisać wyboru. Spróbuj ponownie.",
        "open_lesson": "Otwórz lekcję", "open_review": "Otwórz powtórkę",
        "pilot": "Na razie dostępna jest jedna lekcja próbna A1: zamawianie w kawiarni.",
        "review": "Powtórz zwrot zapisany podczas lekcji hiszpańskiego.",
        "today": "Dzisiaj", "learn": "Nauka", "practice": "Ćwiczenia",
    },
    "en": {
        "heading": "Study language", "save": "Save choice",
        "hint": "Switching courses does not change the menu language or remove progress.",
        "invalid": "Choose an available language.", "error": "Could not save your choice. Try again.",
        "open_lesson": "Open lesson", "open_review": "Open review",
        "pilot": "One A1 sample lesson is available: ordering at a café.",
        "review": "Review the phrase you saved in the Spanish lesson.",
        "today": "Today", "learn": "Learn", "practice": "Practice",
    },
}

SURFACES = {"home": "today", "learn-hub": "learn", "practice-hub": "practice"}
POLISH_BROWSER_ROUTES = frozenset({
    "course", "topic-journey", "daily-tasks", "learning-history", "learning-space",
    "lesson", "lesson-step", "lesson-note", "toggle-lesson-bookmark", "reading-library",
    "reader", "toggle-reading-bookmark", "add-dictionary-word", "news-library", "dictionary",
    "dictionary-practice", "dictionary-practice-step", "remove-dictionary-word", "global-search",
    "saved-learning", "mistake-notebook", "mistake-practice", "lesson-notes", "delete-lesson-note",
    "collections", "create-collection", "collection-action", "remove-collection-item",
    "add-material-to-collection", "b1-exam-prep", "b1-training-run", "b1-weekly-mock",
    "b1-exam-simulation", "diagnostic", "placement-check", "b1-writing-history-save",
    "b1-exam-writing", "writing-practice", "interaction-practice", "listening-practice",
    "ai-writing-review", "ai-speech-transcribe", "ai-speech-review", "onboarding",
})


def enabled():
    return settings.STUDY_LANGUAGE_SWITCH_ENABLED


def available_codes():
    return {entry["code"] for entry in study_languages_context()["courses"]}


def active_code(user):
    value = getattr(user, "study_language", "pl")
    return value if enabled() and value in available_codes() else "pl"


def preference_context(request, *, selected=None, error=""):
    catalogue = study_languages_context()["courses"]
    locale = (get_language() or "ru").split("-", 1)[0]
    copy = PREFERENCE_COPY.get(locale, PREFERENCE_COPY["ru"])
    code = selected or active_code(getattr(request, "supabase_user", None))
    selected_course = next((course for course in catalogue if course["code"] == code), catalogue[0])
    return {"copy": copy, "courses": catalogue, "selected": selected_course, "error": error}


def study_mode_context(request):
    if not enabled() or not getattr(request, "supabase_user", None):
        return {}
    return {"study_mode": preference_context(request)}


def private(response):
    add_never_cache_headers(response)
    return response


class StudyModeMiddleware:
    """Switch browser learning surfaces only. Existing native APIs are unchanged."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        user = getattr(request, "supabase_user", None)
        if not user or active_code(user) != "es":
            return None

        route = request.resolver_match.url_name
        safe_read = request.method in {"GET", "HEAD"}
        if route in SURFACES and safe_read:
            return private(render(request, "study_mode_home.html", {
                "surface": SURFACES[route],
                "lesson_url": reverse("spanish-cafe-pilot"),
                "review_url": reverse("spanish-cafe-pilot") + "?phase=review",
            }))
        if route == "profile":
            return private(redirect("study-language-preferences")) if safe_read else private(HttpResponse(status=409))
        if route in POLISH_BROWSER_ROUTES:
            return private(redirect("learn-hub")) if safe_read else private(HttpResponse(status=409))
        return None
