"""Owner-authorized access to the same course checkpoints the web presents."""
import json

from django.conf import settings
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_safe

from polskiflow.api_views import _error_response, _mutation_rate_limit, _private_response, _valid_bearer, require_supabase_user
from polskiflow.checkpoint_store import checkpoint_completion_status, load_checkpoint_completions
from polskiflow.content import course_topics
from polskiflow.study_mode import active_code
from polskiflow.unit_checkpoints import checkpoint_questions, course_units, grade_checkpoint

_RESOURCE = "course-checkpoint"
_LEVELS = {"pl": ("A1", "A2", "B1", "B2", "C1", "C2"), "es": ("A1", "A2", "B1", "B2")}


def _enabled(course_id):
    return course_id == "pl" or course_id == "es" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS


def _available(course_id, level):
    topics = course_topics() if course_id == "pl" else []
    by_id = {topic["id"]: topic for topic in topics}
    return course_units(course_id, level, topics=topics), by_id


def _not_found():
    return _error_response("checkpoint_not_found", "Course checkpoint was not found", 404)


def _unit_info(course_id, level, unit):
    return {"course_id": course_id, "level": level, "unit_id": unit.key, "title": unit.title}


def _public_question(question):
    return {key: question[key] for key in ("key", "prompt", "options", "subject")}


def _version(course_id, level, unit_id, questions):
    value = json.dumps([
        course_id, level, unit_id,
        [{**_public_question(q), "correct": q["correct"]} for q in questions],
    ], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return salted_hmac("course-checkpoint-v1", value, algorithm="sha256").hexdigest()


@require_safe
@require_supabase_user
def course_checkpoints_v1(request, course_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    user = request.supabase_user
    if course_id == "active":
        course_id = active_code(user)
    if not _enabled(course_id):
        return _not_found()
    requested = request.GET.getlist("level")
    if len(requested) > 1:
        return _error_response("validation_error", "Provide at most one level", 400)
    level = requested[0].upper() if requested else (
        user.spanish_level if course_id == "es" and user.spanish_level in _LEVELS["es"] else "A1"
    )
    if level not in _LEVELS[course_id]:
        return _not_found()
    units, topics = _available(course_id, level)
    confirmed = load_checkpoint_completions(request, course_id)
    return _private_response(_RESOURCE, {
        "course_id": course_id, "level": level,
        "completion_status": "available" if confirmed is not None else (
            "unconfirmed" if settings.CHECKPOINT_ACCOUNT_SYNC_ENABLED else "disabled"
        ),
        "checkpoints": [
            {
                **_unit_info(course_id, level, unit), "question_count": len(questions),
                "completed_on": day.isoformat() if (day := (confirmed or {}).get((level, unit.key))) else None,
            }
            for unit in units if (questions := checkpoint_questions(course_id, unit, topics))
        ],
    })


@csrf_exempt
@require_http_methods(["GET", "HEAD", "POST"])
@require_supabase_user
def course_checkpoint_v1(request, course_id, level, unit_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    level = level.upper()
    if not _enabled(course_id) or level not in _LEVELS[course_id]:
        return _not_found()
    if request.method == "POST":
        if limited := _mutation_rate_limit(request, "answer"):
            return limited
        if request.content_type != "application/json":
            return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
        if len(request.body) > 4096:
            return _error_response("payload_too_large", "Request body is too large", 413)
        try:
            payload = json.loads(request.body)
        except (ValueError, UnicodeError):
            return _error_response("invalid_json", "Request body must be valid JSON", 400)
        if (not isinstance(payload, dict) or set(payload) != {"version", "answers"}
                or not isinstance(payload["version"], str) or len(payload["version"]) != 64
                or not isinstance(payload["answers"], dict)):
            return _error_response("validation_error", "Provide the checkpoint version and answers", 400)

    units, topics = _available(course_id, level)
    unit = next((unit for unit in units if unit.key == unit_id), None)
    if unit is None or not (questions := checkpoint_questions(course_id, unit, topics)):
        return _not_found()
    version = _version(course_id, level, unit_id, questions)
    info = _unit_info(course_id, level, unit)
    if request.method != "POST":
        return _private_response(_RESOURCE, {
            **info, "version": version, "questions": [_public_question(q) for q in questions],
        })
    if not constant_time_compare(version, payload["version"]):
        return _error_response("checkpoint_changed", "Reload the checkpoint before submitting", 409)
    answers = payload["answers"]
    if set(answers) != {q["key"] for q in questions}:
        return _error_response("validation_error", "Answer each question exactly once", 400)
    result = grade_checkpoint(questions, answers)
    if any(row["selected"] is None for row in result["questions"]):
        return _error_response("validation_error", "Choose an available option for each question", 400)
    status, completed_on = checkpoint_completion_status(
        request, course_id, level, unit_id, passed=result["passed"], today=timezone.localdate(),
    )
    return _private_response(_RESOURCE, {
        "completion_status": status, "completed_on": completed_on.isoformat() if completed_on else None,
        **info, "score": result["score"], "total": len(questions), "passed": result["passed"],
        "questions": [
            {"key": row["key"], "correct": row["valid"], "correct_index": row["correct"]}
            for row in result["questions"]
        ],
    })
