"""Opt-in daily aggregates. Never send paths, IPs, cookies or learner text to storage."""

import json
from urllib.error import URLError
from urllib.request import Request

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.http import require_POST

from polskiflow.beta_metrics import service_headers
from polskiflow.supabase_http import supabase_urlopen as urlopen


def configured():
    return bool(settings.LEARNING_FUNNEL_ENABLED and settings.LEARNING_FUNNEL_SERVICE_KEY and settings.SUPABASE_URL)


def context(request):
    return {"learning_funnel_enabled": configured() and bool(getattr(request, "supabase_user", None))}


def count(event, language, lesson=""):
    if not configured():
        return False
    data = {"p_event": event, "p_language": language, "p_lesson": lesson}
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/rpc/count_learning_funnel",
        data=json.dumps(data).encode(), method="POST",
        headers=service_headers(settings.LEARNING_FUNNEL_SERVICE_KEY),
    )
    try:
        with urlopen(request, timeout=0.6):
            return True
    except (URLError, OSError):
        return False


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
    if not all(isinstance(value, str) for value in (event, language, lesson)) or language not in ("pl", "es"):
        return HttpResponse(status=400)
    if event == "today_open" and not lesson:
        ok = count(event, language)
    elif event in ("lesson_open", "audio_play") and lesson:
        from polskiflow.content import task
        from polskiflow.spanish_lessons import BY_ID

        if not (lesson in BY_ID if language == "es" else task(lesson)):
            return HttpResponse(status=400)
        ok = count(event, language, lesson)
    else:
        return HttpResponse(status=400)
    return HttpResponse(status=204 if ok else 503)
