"""Writing and listening practice views for the Polish course."""

from django.core import signing
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import PROFILE_LEVELS, _no_store, require_browser_user
from polskiflow.b2_listening_store import load_listening_results, save_listening_result
from polskiflow.domain.b2_listening_followup import (
    attempt_state,
    followup as b2_listening_followup,
    grade as grade_b2_listening,
)
from polskiflow.domain.writing_reinforcement import enrich_writing_prompts
from polskiflow.progress_store import load_profile_level


def _practice_level_resolution(request, available_levels, fallback):
    """Return (resolved_available_level, requested_or_profile_level)."""
    level = request.GET.get("level", "").upper()
    if level not in PROFILE_LEVELS:
        saved = load_profile_level(request.supabase_access_token, request.supabase_user.id)
        level = saved.upper() if saved else fallback
    if level not in PROFILE_LEVELS:
        return fallback, fallback
    resolved = next(
        (candidate for candidate in reversed(PROFILE_LEVELS[:PROFILE_LEVELS.index(level) + 1])
         if candidate in available_levels),
        next(iter(available_levels)),
    )
    return resolved, level


def _practice_level(request, available_levels, fallback):
    """Keep specific older links usable while using the profile for normal entry."""
    return _practice_level_resolution(request, available_levels, fallback)[0]


@require_browser_user
def writing_practice(request: HttpRequest) -> HttpResponse:
    """Browser-local writing practice with optional, explicit AI feedback across all 4 courses."""
    from polskiflow.ai_writing import assignment_token, practice_assignment, writing_ai_available
    from polskiflow.multicourse_writing_data import MULTICOURSE_WRITING_PROMPTS
    from polskiflow.package_level import package_course_level
    from polskiflow.polish_practice_data import WRITING_PROMPTS
    from polskiflow.spanish_level import spanish_level_preference
    from polskiflow.study_mode import active_web_code

    course_code = active_web_code(request)
    if course_code in MULTICOURSE_WRITING_PROMPTS:
        prompts_by_level = MULTICOURSE_WRITING_PROMPTS[course_code]
        requested = request.GET.get("level", "").upper()
        if requested in prompts_by_level:
            selected_level = requested
        elif course_code == "es":
            pref = spanish_level_preference(request)
            selected_level = pref if pref in prompts_by_level else "A1"
        else:
            pref = package_course_level(request, course_code)
            selected_level = pref if pref in prompts_by_level else "A1"
        source_level = selected_level
        writing_lang = "it" if course_code == "it-pilot" else course_code
    else:
        prompts_by_level = WRITING_PROMPTS
        selected_level, source_level = _practice_level_resolution(request, WRITING_PROMPTS, "B1")
        writing_lang = "pl"

    return _no_store(render(
        request,
        "writing.html",
        {
            "writing_prompts": tuple(
                {**prompt, "ai_token": assignment_token(request.supabase_user.id, practice_assignment(prompt, selected_level))}
                for prompt in enrich_writing_prompts(prompts_by_level[selected_level])
            ),
            "writing_ai_available": writing_ai_available(),
            "selected_writing_level": selected_level,
            "writing_lang": writing_lang,
            "c1_c2_fallback_level": source_level if source_level in {"C1", "C2"} and selected_level == "B2" else "",
        },
    ))


@require_browser_user
@require_http_methods(["GET", "POST"])
def listening_practice(request: HttpRequest) -> HttpResponse:
    """Listening practice with an owner-scoped B2 result and follow-up."""
    from polskiflow.study_mode import active_web_code

    course_code = active_web_code(request)
    if course_code != "pl":
        return _multicourse_listening_practice(request, course_code)

    from polskiflow.polish_practice_data import (
        LISTENING_B1,
        LISTENING_B2,
        LISTENING_DIALOGUE,
        LISTENING_ITEMS,
    )

    b2_state = request.POST.get('b2_attempt') or attempt_state(request.supabase_user.id)
    b2_saved = None
    b2_result = None
    b2_error = False
    if request.method == 'POST' and (
        request.POST.get('active_section') == 'b2-listening'
        or any(question['id'] in request.POST for question in LISTENING_B2['questions'])
    ):
        if request.POST.get('b2_attempt'):
            try:
                b2_result = grade_b2_listening(
                    request.supabase_user.id, b2_state, request.POST, LISTENING_B2['questions']
                )
            except (signing.BadSignature, ValueError, TypeError, KeyError):
                return HttpResponse('Invalid listening attempt', status=400)
            b2_saved = save_listening_result(request.supabase_access_token, request.supabase_user.id, b2_result)
            if b2_saved:
                return _no_store(redirect('/listening/?result=' + b2_result['attempt_id'] + '#b2-listening'))
        b2_error = True
    elif request.GET.get('result'):
        rows = load_listening_results(request.supabase_access_token, request.supabase_user.id, request.GET['result'])
        if rows:
            b2_result, b2_saved = rows[0], True
        else:
            b2_error = True
    b2_followup = b2_listening_followup(b2_result) if b2_saved else None
    submitted = request.method == "POST"
    answers = {item["id"]: request.POST.get(item["id"], "") for item in LISTENING_ITEMS}
    display_items = tuple(
        {
            **item,
            "selected": answers[item["id"]],
            "is_correct": submitted and answers[item["id"]] == item["answer"],
        }
        for item in LISTENING_ITEMS
    )
    score = sum(item["is_correct"] for item in display_items) if submitted else None
    dialogue_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_DIALOGUE["questions"]
    }
    dialogue_questions = tuple(
        {
            **question,
            "selected": dialogue_answers[question["id"]],
            "is_correct": submitted
            and dialogue_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_DIALOGUE["questions"]
    )
    dialogue_submitted = submitted and any(dialogue_answers.values())
    dialogue_score = (
        sum(question["is_correct"] for question in dialogue_questions)
        if dialogue_submitted
        else None
    )
    from polskiflow.audio_cdn import audio_static_url
    from polskiflow.domain.practice_listening_media import manifest, practice_media

    def media_urls(name, content):
        paths = practice_media(name, content["lines"])
        return {
            part: audio_static_url(path, version=manifest()[f"{name}-{part}"]["sha256"][:12])
            for part, path in paths.items()
        } if paths else {}

    dialogue = {**LISTENING_DIALOGUE, "questions": dialogue_questions, "media": media_urls("dialogue", LISTENING_DIALOGUE)}
    b1_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_B1["questions"]
    }
    b1_questions = tuple(
        {
            **question,
            "selected": b1_answers[question["id"]],
            "is_correct": submitted
            and b1_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_B1["questions"]
    )
    b1_submitted = submitted and any(b1_answers.values())
    b1_listening = {**LISTENING_B1, "questions": b1_questions, "media": media_urls("b1", LISTENING_B1)}
    b2_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_B2["questions"]
    }
    b2_questions = tuple(
        {
            **question,
            "selected": b2_answers[question["id"]],
            "is_correct": submitted
            and b2_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_B2["questions"]
    )
    b2_submitted = (submitted and any(b2_answers.values())) or b2_saved is True
    if b2_saved:
        b2_questions = tuple(
            {**question, 'is_correct': not bool(b2_result['missed_mask'] & (1 << index))}
            for index, question in enumerate(b2_questions)
        )
    b2_listening = {**LISTENING_B2, "questions": b2_questions, "media": media_urls("b2", LISTENING_B2)}
    from polskiflow.domain.native_listening import LISTENING_C1, LISTENING_C2

    c1_answers = {q["id"]: request.POST.get(q["id"], "") for q in LISTENING_C1["questions"]}
    c1_questions = tuple(
        {**q, "selected": c1_answers[q["id"]], "is_correct": submitted and c1_answers[q["id"]] == q["answer"]}
        for q in LISTENING_C1["questions"]
    )
    c1_submitted = submitted and any(c1_answers.values())
    c1_listening = {
        **LISTENING_C1,
        "questions": c1_questions,
        "media": media_urls("c1-energy-transition-debate", LISTENING_C1),
    }

    c2_answers = {q["id"]: request.POST.get(q["id"], "") for q in LISTENING_C2["questions"]}
    c2_questions = tuple(
        {**q, "selected": c2_answers[q["id"]], "is_correct": submitted and c2_answers[q["id"]] == q["answer"]}
        for q in LISTENING_C2["questions"]
    )
    c2_submitted = submitted and any(c2_answers.values())
    c2_listening = {
        **LISTENING_C2,
        "questions": c2_questions,
        "media": media_urls("c2-editorial-ethics-panel", LISTENING_C2),
    }

    word_submitted = submitted and any(answers.values())
    active_section = request.POST.get("active_section", "")
    listening_sections = {
        "A1": "a1-a2-listening", "A2": "a1-a2-listening",
        "B1": "b1-listening", "B2": "b2-listening",
        "C1": "c1-listening", "C2": "c2-listening",
    }
    c1_c2_fallback_level = ""
    if active_section not in {*listening_sections.values(), "listening-words"}:
        if c2_submitted:
            active_section = "c2-listening"
        elif c1_submitted:
            active_section = "c1-listening"
        elif b2_submitted or request.GET.get("result"):
            active_section = "b2-listening"
        elif b1_submitted:
            active_section = "b1-listening"
        elif word_submitted:
            active_section = "listening-words"
        elif submitted:
            active_section = "a1-a2-listening"
        else:
            resolved_level, _source_level = _practice_level_resolution(request, listening_sections, "A1")
            active_section = listening_sections[resolved_level]
    response = render(
        request,
        "listening.html",
        {
            "listening_items": display_items,
            "score": score,
            "submitted": word_submitted,
            "listening_active_section": active_section,
            "c1_c2_fallback_level": c1_c2_fallback_level,
            "dialogue": dialogue,
            "c1_listening": c1_listening,
            "c1_submitted": c1_submitted,
            "c2_listening": c2_listening,
            "c2_submitted": c2_submitted,
            "dialogue_submitted": dialogue_submitted,
            "dialogue_score": dialogue_score,
            "b1_listening": b1_listening,
            "b1_submitted": b1_submitted,
            "b1_score": sum(question["is_correct"] for question in b1_questions)
            if b1_submitted
            else None,
            "b2_state": b2_state, "b2_saved": b2_saved, "b2_error": b2_error,
            "b2_followup": b2_followup,
            "is_polish_listening": True,
            "listening_lang": "pl",
            "listening_speech_lang": "pl-PL",
            "b2_listening": b2_listening,
            "b2_submitted": b2_submitted,
            "b2_score": sum(question["is_correct"] for question in b2_questions)
            if b2_submitted
            else None,
        },
    )

    return _no_store(response)


def _multicourse_listening_practice(request: HttpRequest, course_code: str) -> HttpResponse:
    """Serve A1-B2 listening comprehension with browser speech synthesis for ES/EN/IT."""
    from polskiflow.multicourse_listening_data import LISTENING_COURSES

    bundle = LISTENING_COURSES.get(course_code, LISTENING_COURSES["es"])
    submitted = request.method == "POST"

    def _grade(section):
        answers = {q["id"]: request.POST.get(q["id"], "") for q in section["questions"]}
        questions = tuple(
            {**q, "selected": answers[q["id"]], "is_correct": submitted and answers[q["id"]] == q["answer"]}
            for q in section["questions"]
        )
        section_submitted = submitted and any(answers.values())
        score = sum(q["is_correct"] for q in questions) if section_submitted else None
        return {**section, "questions": questions, "media": {}}, section_submitted, score

    dialogue, dialogue_submitted, dialogue_score = _grade(bundle["dialogue"])
    b1_listening, b1_submitted, b1_score = _grade(bundle["b1"])
    b2_listening, b2_submitted, b2_score = _grade(bundle["b2"])

    listening_sections = {
        "A1": "a1-a2-listening",
        "A2": "a1-a2-listening",
        "B1": "b1-listening",
        "B2": "b2-listening",
    }
    active_section = request.POST.get("active_section", "")
    if active_section not in set(listening_sections.values()):
        if b2_submitted:
            active_section = "b2-listening"
        elif b1_submitted:
            active_section = "b1-listening"
        elif dialogue_submitted:
            active_section = "a1-a2-listening"
        else:
            if course_code == "es":
                from polskiflow.spanish_level import spanish_level_preference

                saved = spanish_level_preference(request) or "A1"
            else:
                from polskiflow.package_level import package_course_level

                saved = package_course_level(request, course_code) or "A1"
            active_section = listening_sections.get(saved.upper(), "a1-a2-listening")

    response = render(
        request,
        "listening.html",
        {
            "is_polish_listening": False,
            "listening_lang": bundle["lang"],
            "listening_speech_lang": bundle["speech_lang"],
            "listening_items": (),
            "score": None,
            "submitted": False,
            "listening_active_section": active_section,
            "c1_c2_fallback_level": "",
            "dialogue": dialogue,
            "dialogue_submitted": dialogue_submitted,
            "dialogue_score": dialogue_score,
            "b1_listening": b1_listening,
            "b1_submitted": b1_submitted,
            "b1_score": b1_score,
            "b2_listening": b2_listening,
            "b2_submitted": b2_submitted,
            "b2_score": b2_score,
            "b2_state": "",
            "b2_saved": None,
            "b2_error": False,
            "b2_followup": None,
            "c1_listening": None,
            "c1_submitted": False,
            "c2_listening": None,
            "c2_submitted": False,
        },
    )
    return _no_store(response)
