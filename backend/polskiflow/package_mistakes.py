"""Mistake review queue for package courses (English and Italian)."""

from __future__ import annotations

from django.conf import settings
from django.core import signing
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.english_course import ENGLISH_COURSE_ID, english_course, english_course_enabled
from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_allowed, italian_pilot_course
from polskiflow.spanish_lessons import interface_language
from polskiflow.study_mode import active_web_code

MISTAKE_SALT = "lingoflow.pkg.mistakes.v1"
MISTAKE_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
MAX_MISTAKES = 30

COPY = {
    "ru": {
        "title": "Работа над ошибками",
        "back": "Практика",
        "check": "Проверить",
        "fixed": "Исправлено — убрано из очереди.",
        "still_wrong": "Пока неверно — осталось в очереди.",
        "correct_answer": "Верный ответ:",
        "open_reading": "Открыть урок",
        "empty_title": "Ошибок в очереди нет",
        "empty_cta": "Перейти к урокам",
        "remaining": "В очереди",
    },
    "pl": {
        "title": "Praca nad błędami",
        "back": "Praktyka",
        "check": "Sprawdź",
        "fixed": "Poprawiono — usunięto z kolejki.",
        "still_wrong": "Jeszcze błędnie — zostaje w kolejce.",
        "correct_answer": "Poprawna odpowiedź:",
        "open_reading": "Otwórz lekcję",
        "empty_title": "Brak błędów w kolejce",
        "empty_cta": "Przejdź do lekcji",
        "remaining": "W kolejce",
    },
    "en": {
        "title": "Mistakes review",
        "back": "Practice",
        "check": "Check",
        "fixed": "Fixed — removed from the queue.",
        "still_wrong": "Not quite — kept in the queue.",
        "correct_answer": "Correct answer:",
        "open_reading": "Open lesson",
        "empty_title": "No mistakes in the queue",
        "empty_cta": "Go to lessons",
        "remaining": "In queue",
    },
}


def _cookie_name(course_id: str) -> str:
    return f"lingoflow_pkg_mistakes_{course_id.replace('-', '_')}"


def load_package_mistakes(request, course_id: str) -> list[str]:
    user = getattr(request, "supabase_user", None)
    if not user:
        return []
    raw = request.COOKIES.get(_cookie_name(course_id), "")
    if not raw:
        return []
    try:
        payload = signing.loads(raw, salt=MISTAKE_SALT, max_age=MISTAKE_COOKIE_MAX_AGE)
    except signing.BadSignature:
        return []
    if not isinstance(payload, dict) or not constant_time_compare(str(payload.get("u", "")), str(user.id)):
        return []
    items = payload.get("k")
    if not isinstance(items, list):
        return []
    return [str(k) for k in items if isinstance(k, str)][:MAX_MISTAKES]


def _save_package_mistakes(request, response, course_id: str, keys: list[str]) -> None:
    user = getattr(request, "supabase_user", None)
    if not user:
        return
    deduped = list(dict.fromkeys(keys))[:MAX_MISTAKES]
    token = signing.dumps({"u": str(user.id), "k": deduped}, salt=MISTAKE_SALT)
    response.set_cookie(
        _cookie_name(course_id),
        token,
        max_age=MISTAKE_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=settings.AUTH_COOKIE_SECURE,
        path="/",
    )


def record_package_mistake(request, response, course_id: str, activity_id: str) -> None:
    keys = load_package_mistakes(request, course_id)
    if activity_id not in keys:
        keys.append(activity_id)
        _save_package_mistakes(request, response, course_id, keys)


def clear_package_mistake(request, response, course_id: str, activity_id: str) -> None:
    keys = load_package_mistakes(request, course_id)
    if activity_id in keys:
        keys = [k for k in keys if k != activity_id]
        _save_package_mistakes(request, response, course_id, keys)


def _course_for_id(request, course_id: str):
    if course_id == ENGLISH_COURSE_ID and english_course_enabled():
        return english_course(), "en", False
    if course_id == ITALIAN_PILOT_ID and italian_pilot_allowed(request.supabase_user):
        return italian_pilot_course(), "it", True
    raise Http404


def _lesson_url(course_id: str, activity_id: str, *, pilot: bool) -> str:
    if pilot:
        return reverse("italian-pilot-activity", args=(activity_id,))
    return reverse("package-course-lesson", args=(course_id, activity_id))


def _resolve_items(course, keys: list[str], *, pilot: bool) -> list[dict]:
    items = []
    for activity_id in keys:
        if activity_id not in course.activities:
            continue
        question = course.web_question(activity_id)
        options = question.get("options") or ()
        if not options:
            continue
        items.append({
            "key": activity_id,
            "level": course.activities[activity_id]["level"],
            "prompt": question["prompt"],
            "options": options,
            "reading_url": _lesson_url(course.id, activity_id, pilot=pilot),
        })
    return items


def _package_mistakes_view(request, course_id: str):
    if active_web_code(request) != course_id:
        raise Http404
    course, lang_code, pilot = _course_for_id(request, course_id)
    copy = COPY.get(interface_language(), COPY["ru"])
    keys = load_package_mistakes(request, course_id)
    feedback = None
    updated_keys = None

    if request.method == "POST":
        activity_id = request.POST.get("mistake_key", "").strip()
        raw_choice = request.POST.get("choice", "").strip()
        if activity_id in keys and activity_id in course.activities and raw_choice.isdigit():
            question = course.web_question(activity_id)
            options = question.get("options") or ()
            choice_idx = int(raw_choice)
            if 0 <= choice_idx < len(options):
                evaluation = course.evaluate_web(activity_id, {"position": 0, "selected_index": choice_idx})
                if evaluation["correct"]:
                    keys = [k for k in keys if k != activity_id]
                    updated_keys = keys
                    feedback = {
                        "is_correct": True,
                        "message": copy["fixed"],
                        "correct_text": options[choice_idx],
                        "explanation": evaluation.get("explanation", ""),
                    }
                else:
                    correct_idx = evaluation.get("correct_index")
                    correct_text = (
                        options[correct_idx]
                        if isinstance(correct_idx, int) and 0 <= correct_idx < len(options)
                        else evaluation.get("correct_answer", "")
                    )
                    feedback = {
                        "is_correct": False,
                        "message": copy["still_wrong"],
                        "correct_text": correct_text,
                        "explanation": evaluation.get("explanation", ""),
                    }

    items = _resolve_items(course, keys, pilot=pilot)
    response = render(
        request,
        "spanish_mistakes.html",
        {
            "copy": copy,
            "items": items,
            "current": items[0] if items else None,
            "feedback": feedback,
            "mistake_lang": lang_code,
            "practice_url": reverse("practice-hub"),
            "reading_url": reverse("learn-hub"),
            "navigation_section_override": "practice",
        },
    )
    if updated_keys is not None:
        _save_package_mistakes(request, response, course_id, updated_keys)
    return response


@never_cache
@require_browser_user
@require_http_methods(["GET", "POST"])
def english_mistakes_view(request):
    return _package_mistakes_view(request, ENGLISH_COURSE_ID)


@never_cache
@require_browser_user
@require_http_methods(["GET", "POST"])
def italian_mistakes_view(request):
    return _package_mistakes_view(request, ITALIAN_PILOT_ID)
