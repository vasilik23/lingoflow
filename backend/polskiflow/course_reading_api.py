"""Open a course-scoped reading activity and check a Spanish quiz."""
import json

from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from polskiflow.api_views import (
    _error_response, _mutation_rate_limit, _private_response, _unavailable_response,
    _valid_bearer, _native_reading_detail, require_supabase_user,
)
from polskiflow.spanish_mistakes import mistake_key, sync_mistake_changes
from polskiflow.spanish_pilot import _store_key
from polskiflow.spanish_reading import BY_ID, grade_reading_quiz, reading_audio_urls, reading_storage_key
from polskiflow.study_review_store import finish_study_lesson, load_study_rows

_RESOURCE = "course-reading"


@csrf_exempt
@require_http_methods(["GET", "HEAD", "POST"])
@require_supabase_user
def course_reading_v1(request, course_id, activity_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    prefix = "reading-"
    if not activity_id.startswith(prefix) or len(activity_id) <= len(prefix):
        return _not_found()
    text_id = activity_id[len(prefix):]
    activity = {"course_id": course_id, "activity_id": activity_id}
    if course_id == "pl" and request.method != "POST":
        return _native_reading_detail(request, text_id, activity)
    if course_id != "es" or not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        return _not_found()
    reading = BY_ID.get(text_id)
    if reading is None:
        return _not_found()
    key = _store_key(request)
    if key is None:
        return _unavailable_response(_RESOURCE)
    storage_id = reading_storage_key(text_id)
    localized = reading.localized()
    questions = localized["questions"]
    if request.method != "POST":
        rows = load_study_rows(*key)
        if rows is None:
            return _unavailable_response(_RESOURCE)
        completed = bool(rows.get(storage_id) and rows[storage_id].completed_on)
        return _private_response(_RESOURCE, {
            "activity": activity,
            "text": {
                "id": text_id, "title": localized["title"], "title_es": localized["title_es"],
                "description": localized["summary"], "level": reading.level, "minutes": reading.read_minutes,
                "paragraphs": localized["paragraphs"], "glossary": localized["glossary"],
                "questions": [{k: q[k] for k in ("id", "prompt", "options")} for q in questions],
                "audio": reading_audio_urls(text_id), "completed": completed,
            },
        })

    if limited := _mutation_rate_limit(request, "answer"):
        return limited
    if request.content_type != "application/json":
        return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
    if len(request.body) > 2048:
        return _error_response("payload_too_large", "Request body is too large", 413)
    try:
        payload = json.loads(request.body)
    except (ValueError, UnicodeError):
        return _error_response("invalid_json", "Request body must be valid JSON", 400)
    answers = payload.get("answers") if isinstance(payload, dict) and set(payload) == {"answers"} else None
    if (not isinstance(answers, dict) or set(answers) != {q["id"] for q in questions}
            or any(type(answers[q["id"]]) is not int or not 0 <= answers[q["id"]] < len(q["options"]) for q in questions)):
        return _error_response("validation_error", "Choose one valid option for every question", 400)

    results, score, passed = grade_reading_quiz(questions, answers)
    if passed:
        row = finish_study_lesson(*key, storage_id, timezone.localdate())
        if row is None or row.completed_on is None:
            return _unavailable_response(_RESOURCE)
    sync_mistake_changes(
        request,
        added=[mistake_key(text_id, row["id"]) for row in results if not row["is_correct"]],
        removed=[mistake_key(text_id, row["id"]) for row in results if row["is_correct"]],
    )
    return _private_response(_RESOURCE, {
        "activity": activity, "passed": passed, "score": score, "total": len(questions),
        "completion_saved": passed, "results": results,
    })


def _not_found():
    return _error_response("reading_text_not_found", "Active reading text was not found", 404)
