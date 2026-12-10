"""One listening catalogue and answer shape, with course-specific progress rules."""
import json

from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from polskiflow.api_views import (
    _error_response, _mutation_rate_limit, _private_response, _unavailable_response,
    _valid_bearer, require_supabase_user,
)
from polskiflow.domain.native_listening import (
    NativeListeningError, build_native_listening, evaluate_native_listening_answer,
)
from polskiflow.spanish_api_views import _audio_urls
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_lessons import BY_ID, LESSONS
from polskiflow.spanish_listening_gap import listening_gap_context
from polskiflow.spanish_pilot import _store_key
from polskiflow.study_mode import active_code
from polskiflow.study_review_store import finish_study_lesson, load_study_rows

_RESOURCE = "course-listening"
_GAP = "listening_gap"
_GAP_PREFIX = "int-"
_GAP_SUFFIX = "-listening-gap"
_GAP_QUESTION = "gap"


def _not_found():
    return _error_response("listening_exercise_not_found", "Listening exercise was not found", 404)


def _spanish_enabled(course_id):
    return course_id == "es" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS


@require_safe
@require_supabase_user
def course_listening_v1(request, course_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if course_id == "active":
        course_id = active_code(request.supabase_user)
    if course_id == "pl":
        exercises = [
            {**exercise, "speech_locale": "pl-PL"}
            for exercise in build_native_listening()
        ]
    elif _spanish_enabled(course_id):
        key = _store_key(request)
        rows = load_study_rows(*key) if key else None
        if rows is None:
            return _unavailable_response(_RESOURCE)
        level = request.supabase_user.spanish_level
        exercises = []
        for lesson in LESSONS:
            if level and lesson.level != level:
                continue
            ctx = listening_gap_context(lesson)
            if not ctx:
                continue
            identifier = interactive_storage_key(lesson.id, _GAP)
            audio = _audio_urls(lesson.id)
            completed = bool(rows.get(identifier) and rows[identifier].completed_on)
            exercises.append({
                "id": identifier, "title": lesson.localized()["title"], "level": lesson.level,
                "delivery": "device_tts", "speech_locale": "es-ES",
                "transcript": lesson.phrase, "fragments": [], "completed": completed,
                "media": {"full": audio["phrase_normal"], "slow": audio["phrase_slow"]},
                "questions": [{"id": _GAP_QUESTION, "options": ctx["choices"],
                               "prompt": f"{ctx['options']}\n{ctx['before']}___{ctx['after']}"}],
            })
    else:
        return _not_found()
    return _private_response(_RESOURCE, {"course_id": course_id, "exercises": exercises})


@csrf_exempt
@require_POST
@require_supabase_user
def course_listening_answer_v1(request, course_id, activity_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if course_id != "pl" and not _spanish_enabled(course_id):
        return _not_found()
    if limited := _mutation_rate_limit(request, "answer"):
        return limited
    if request.content_type != "application/json":
        return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
    if len(request.body) > 512:
        return _error_response("payload_too_large", "Request body is too large", 413)
    try:
        payload = json.loads(request.body)
    except (ValueError, UnicodeError):
        return _error_response("invalid_json", "Request body must be valid JSON", 400)
    if (not isinstance(payload, dict) or set(payload) != {"question_id", "selected_index"}
            or not isinstance(payload["question_id"], str) or not 1 <= len(payload["question_id"]) <= 80
            or type(payload["selected_index"]) is not int):
        return _error_response("validation_error", "Use a question_id and selected_index", 400)
    question, index = payload["question_id"], payload["selected_index"]
    if course_id == "pl":
        try:
            outcome = evaluate_native_listening_answer(activity_id, question, index)
        except NativeListeningError as error:
            if str(error) == "exercise_not_found":
                return _not_found()
            return _error_response("validation_error", str(error), 400)
        outcome["completion_saved"] = False  # Polish listening has no completion write.
    else:
        if not activity_id.startswith(_GAP_PREFIX) or not activity_id.endswith(_GAP_SUFFIX):
            return _not_found()
        lesson = BY_ID.get(activity_id[len(_GAP_PREFIX):-len(_GAP_SUFFIX)])
        ctx = listening_gap_context(lesson) if lesson else None
        if not ctx:
            return _not_found()
        if question != _GAP_QUESTION or not 0 <= index < len(ctx["choices"]):
            return _error_response("validation_error", "Choose a valid option for this question", 400)
        key = _store_key(request)
        if key is None:
            return _unavailable_response(_RESOURCE)
        correct = index == ctx["answer_index"]
        if correct:
            saved = finish_study_lesson(*key, activity_id, timezone.localdate())
            if not saved or saved.completed_on is None:
                return _unavailable_response(_RESOURCE)
        outcome = {
            "question_id": question, "correct": correct, "correct_index": index if correct else None,
            "explanation": ctx["correct" if correct else "wrong"], "completion_saved": correct,
        }
    return _private_response(_RESOURCE, {
        "activity": {"course_id": course_id, "activity_id": activity_id}, **outcome,
    })
