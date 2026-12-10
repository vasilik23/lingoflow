"""One dialogue-turn contract for existing Polish choices and Spanish roleplays."""
import json

from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from polskiflow.api_views import (
    _error_response, _mutation_rate_limit, _private_response, _unavailable_response,
    _valid_bearer, require_supabase_user,
)
from polskiflow.domain.interaction_scenarios import SCENARIOS
from polskiflow.domain.native_interaction import NativeInteractionError, evaluate_native_interaction
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_pilot import _store_key
from polskiflow.spanish_roleplay import roleplay_context
from polskiflow.study_review_store import finish_study_lesson

_RESOURCE = "course-dialogue"
_PREFIX = "int-"
_SUFFIX = "-roleplay"


class InvalidDialogueChoice(ValueError):
    pass


def _spanish_turn(context, path):
    nodes = context["flow"]["nodes"]
    node = nodes["start"]
    for choice_id in path:
        options = node["choices"]
        selected = next((choice for index, choice in enumerate(options) if str(index) == choice_id), None)
        if selected is None or node.get("result"):
            raise InvalidDialogueChoice
        node = nodes[selected["target"]]
    result = node.get("result")
    return {
        "status": result or "continue",
        "turn": {"line": node["line"], "choices": [
            {"id": str(index), "text": choice["label"]} for index, choice in enumerate(node["choices"])
        ]},
        "explanation": context["flow"]["results"].get(result, ""),
    }


def _polish_turn(scenario, path):
    if not path:
        return {
            "status": "continue",
            "turn": {"line": scenario.prompt, "choices": [
                {"id": option.id, "text": option.text} for option in scenario.options
            ]},
            "explanation": "",
        }
    if len(path) != 1:
        raise InvalidDialogueChoice
    response = evaluate_native_interaction(scenario.id, {"option_id": path[0]})
    return {
        "status": "success" if response["correct"] else "miss",
        "turn": None, "explanation": response["explanation"],
        "correct_option_id": response["correct_option_id"],
    }


@csrf_exempt
@require_http_methods(["GET", "HEAD", "POST"])
@require_supabase_user
def course_dialogue_v1(request, course_id, activity_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    scenario, context = None, None
    if course_id == "pl":
        scenario = next((item for item in SCENARIOS if item.id == activity_id), None)
    elif (course_id == "es" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
          and activity_id.startswith(_PREFIX) and activity_id.endswith(_SUFFIX)):
        lesson_id = activity_id[len(_PREFIX):-len(_SUFFIX)]
        if lesson_id in BY_ID:
            context = roleplay_context(lesson_id)
    if scenario is None and not context:
        return _error_response("dialogue_not_found", "Dialogue was not found", 404)

    path = []
    if request.method == "POST":
        if limited := _mutation_rate_limit(request, "answer"):
            return limited
        if request.content_type != "application/json":
            return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
        if len(request.body) > 1024:
            return _error_response("payload_too_large", "Request body is too large", 413)
        try:
            payload = json.loads(request.body)
        except (ValueError, UnicodeError):
            return _error_response("invalid_json", "Request body must be valid JSON", 400)
        path = payload.get("choices") if isinstance(payload, dict) and set(payload) == {"choices"} else None
        if (not isinstance(path, list) or not 1 <= len(path) <= 16
                or any(not isinstance(item, str) or not 1 <= len(item) <= 40 for item in path)):
            return _error_response("validation_error", "Provide a non-empty dialogue choice history", 400)

    try:
        outcome = _polish_turn(scenario, path) if scenario else _spanish_turn(context, path)
    except (InvalidDialogueChoice, NativeInteractionError):
        return _error_response("validation_error", "Invalid choice in this dialogue", 400)
    saved = False
    if course_id == "es" and outcome["status"] == "success":
        key = _store_key(request)
        row = finish_study_lesson(*key, activity_id, timezone.localdate()) if key else None
        if not row or row.completed_on is None:
            return _unavailable_response(_RESOURCE)
        saved = True
    return _private_response(_RESOURCE, {
        "activity": {"course_id": course_id, "activity_id": activity_id},
        **outcome, "completion_saved": saved,
    })
