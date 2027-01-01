"""Authenticated interaction and mediation practice."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import PROFILE_LEVELS, require_browser_user
from polskiflow.domain.interaction_scenarios import (
    FREE_PRODUCTION_SCENARIOS,
    SPEAKING_SCENARIOS,
    SCENARIOS,
    SEQUENCE_SCENARIOS,
    validate_answer,
    validate_sequence_answer,
)
from polskiflow.multicourse_speaking_data import (
    course_interaction_bundle,
    validate_course_answer,
    validate_course_sequence_answer,
)
from polskiflow.progress_store import load_profile_level
from polskiflow.study_mode import active_web_code


INTERACTION_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
MULTICOURSE_LEVELS = ("A1", "A2", "B1", "B2")


def _resolve_interaction_level(request: HttpRequest, course_code: str = "pl") -> tuple[str, str, str, str]:
    """Return (active_level, course_level, requested_query, c1_c2_fallback)."""
    allowed_levels = PROFILE_LEVELS if course_code == "pl" else MULTICOURSE_LEVELS
    requested = request.GET.get("level", "").strip().upper()
    if requested == "ALL":
        return "all", "", "all", ""
    if requested in allowed_levels:
        return requested, requested, requested, ""
    if course_code == "es":
        from polskiflow.spanish_level import spanish_level_preference

        saved = spanish_level_preference(request)
    elif course_code in {"en", "it-pilot"}:
        from polskiflow.package_level import package_course_level

        saved = package_course_level(request, course_code)
    else:
        saved = load_profile_level(request.supabase_access_token, request.supabase_user.id)
    saved_upper = saved.upper() if isinstance(saved, str) else ""
    if saved_upper in allowed_levels:
        return saved_upper, saved_upper, "", ""
    return "all", "", "", ""


@require_browser_user
@require_http_methods(["GET", "POST"])
def interaction_practice(request: HttpRequest) -> HttpResponse:
    course_code = active_web_code(request)
    is_polish = course_code == "pl"
    result = None
    error = ""
    status = 200

    if request.method == "POST":
        task_type = request.POST.get("task_type", "choice")
        allowed_fields = {"csrfmiddlewaretoken", "scenario_id", "task_type"}
        allowed_fields.add("block_id" if task_type == "sequence" else "option_id")
        unexpected_fields = set(request.POST) - allowed_fields
        has_single_values = (
            len(request.POST.getlist("scenario_id")) == 1
            and len(request.POST.getlist("task_type")) <= 1
        )
        if unexpected_fields or not has_single_values:
            error = "Не удалось проверить ответ. Обновите страницу и попробуйте снова."
            status = 400
        else:
            scenario_id = request.POST.get("scenario_id", "")
            try:
                if task_type == "choice":
                    option_id = request.POST.get("option_id", "")
                    if len(request.POST.getlist("option_id")) != 1:
                        raise ValueError("Выберите один из предложенных ответов.")
                    if is_polish:
                        scenario, is_correct = validate_answer(scenario_id, option_id)
                    else:
                        scenario, is_correct = validate_course_answer(course_code, scenario_id, option_id)
                elif task_type == "sequence":
                    if is_polish:
                        scenario, is_correct = validate_sequence_answer(
                            scenario_id, tuple(request.POST.getlist("block_id"))
                        )
                    else:
                        scenario, is_correct = validate_course_sequence_answer(
                            course_code, scenario_id, tuple(request.POST.getlist("block_id"))
                        )
                else:
                    raise ValueError("Неизвестный формат задания.")
            except ValueError as exc:
                error = str(exc)
                status = 400
            else:
                result = {
                    "scenario": scenario,
                    "is_correct": is_correct,
                    "task_type": task_type,
                }
                if task_type == "choice":
                    result["selected_option"] = next(
                        option for option in scenario.options if option.id == option_id
                    )
                    result["correct_option"] = next(
                        option
                        for option in scenario.options
                        if option.id == scenario.correct_option_id
                    )
                else:
                    blocks_by_id = {block.id: block for block in scenario.blocks}
                    result["correct_blocks"] = tuple(
                        blocks_by_id[block_id] for block_id in scenario.correct_order
                    )

    active_level, course_level, requested_level_query, c1_c2_fallback_level = (
        _resolve_interaction_level(request, course_code)
    )
    levels_tuple = INTERACTION_LEVELS if is_polish else MULTICOURSE_LEVELS
    if (
        result is not None
        and active_level != "all"
        and result["scenario"].level in levels_tuple
        and result["scenario"].level != active_level
    ):
        active_level = result["scenario"].level

    def _for_level(items):
        if active_level == "all":
            return items
        return tuple(item for item in items if item.level == active_level)

    if is_polish:
        all_speaking, all_choice, all_sequence, all_free, interaction_lang = (
            SPEAKING_SCENARIOS,
            SCENARIOS,
            SEQUENCE_SCENARIOS,
            FREE_PRODUCTION_SCENARIOS,
            "pl",
        )
    else:
        all_speaking, all_choice, all_sequence, all_free, interaction_lang = (
            course_interaction_bundle(course_code)
        )

    scenarios = _for_level(all_choice)
    sequence_scenarios = _for_level(all_sequence)
    free_production_scenarios = _for_level(all_free)
    speaking_scenarios = _for_level(all_speaking)
    visible_tasks = (*speaking_scenarios, *scenarios, *sequence_scenarios, *free_production_scenarios)
    default_task = result["scenario"] if result else next(iter(visible_tasks), None)

    return render(
        request,
        "interaction.html",
        {
            "scenarios": scenarios,
            "sequence_scenarios": sequence_scenarios,
            "free_production_scenarios": free_production_scenarios,
            "speaking_scenarios": speaking_scenarios,
            "default_task_id": default_task.id if default_task else "",
            "interaction_levels": levels_tuple,
            "active_interaction_level": active_level,
            "interaction_course_level": course_level,
            "interaction_lang": interaction_lang,
            "requested_level_query": requested_level_query,
            "c1_c2_fallback_level": c1_c2_fallback_level,
            "result": result,
            "error": error,
        },
        status=status,
    )
