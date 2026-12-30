"""Opt-in daily aggregates. Never send paths, IPs, cookies or learner text to storage."""

import json
import re
from urllib.error import URLError
from urllib.request import Request

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.http import require_POST

from polskiflow.beta_metrics import service_headers
from polskiflow.italian_pilot import ITALIAN_PILOT_ID
from polskiflow.supabase_http import supabase_urlopen as urlopen


_COURSES = frozenset({"pl", "es", ITALIAN_PILOT_ID, "en"})
_LESSON_EVENTS = frozenset({"lesson_open", "audio_play", "lesson_complete"})
_LESSON_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def configured():
    return bool(settings.LEARNING_FUNNEL_ENABLED and settings.LEARNING_FUNNEL_SERVICE_KEY and settings.SUPABASE_URL)


def context(request):
    return {"learning_funnel_enabled": configured() and bool(getattr(request, "supabase_user", None))}


def count(event, language, lesson=""):
    if (not configured() or language not in _COURSES
            or not isinstance(lesson, str) or not (
                (event == "today_open" and lesson == "")
                or (event in _LESSON_EVENTS and _LESSON_SLUG.fullmatch(lesson))
            )):
        return False
    data = {"p_event": event, "p_language": language, "p_lesson": lesson}
    try:
        request = Request(
            f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/rpc/count_learning_funnel",
            data=json.dumps(data).encode(), method="POST",
            headers=service_headers(settings.LEARNING_FUNNEL_SERVICE_KEY),
        )
        with urlopen(request, timeout=0.6):
            return True
    except (URLError, OSError, ValueError):
        return False


def observe_lesson_completion(course, lesson, *, acknowledged):
    """Observe a catalog lesson after its authoritative save, never a guess or draft."""
    return acknowledged is True and count("lesson_complete", course, lesson)


@require_POST
def observe(request):
    if not configured():
        return HttpResponse(status=204)
    user = getattr(request, "supabase_user", None)
    if not user:
        return HttpResponse(status=401)
    if request.content_type != "application/json" or len(request.body) > 400:
        return HttpResponse(status=400)
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return HttpResponse(status=400)
    if not isinstance(data, dict) or set(data) != {"event", "language", "lesson"}:
        return HttpResponse(status=400)
    event, language, lesson = data["event"], data["language"], data["lesson"]
    if not all(isinstance(value, str) for value in (event, language, lesson)) or language not in _COURSES:
        return HttpResponse(status=400)
    if language == ITALIAN_PILOT_ID and not _italian_browser_event(request, user, event, lesson):
        return HttpResponse(status=400)
    if event == "today_open" and not lesson:
        ok = count(event, language)
    elif language == ITALIAN_PILOT_ID:
        ok = count(event, language, lesson)
    elif event in ("lesson_open", "audio_play") and lesson:
        if language == "en":
            from polskiflow.english_course import english_course, english_course_enabled

            valid_lesson = english_course_enabled() and lesson in english_course().activities
        elif language == "es":
            from polskiflow.spanish_lessons import BY_ID

            valid_lesson = lesson in BY_ID
        else:
            from polskiflow.content import task

            valid_lesson = bool(task(lesson))
        if not valid_lesson:
            return HttpResponse(status=400)
        ok = count(event, language, lesson)
    else:
        return HttpResponse(status=400)
    return HttpResponse(status=204 if ok else 503)


def _italian_browser_event(request, user, event, activity_id):
    from polskiflow.italian_pilot import italian_pilot_allowed, italian_pilot_course, italian_web_selected

    if event == "today_open":
        return not activity_id and italian_web_selected(request)
    return (event == "lesson_open" and italian_pilot_allowed(user)
            and activity_id in italian_pilot_course().activities)
