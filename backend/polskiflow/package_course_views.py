"""Browser lessons and a backward-compatible choice-only native API."""
from urllib.parse import urlencode

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from polskiflow.api_views import (_error_response, _mutation_rate_limit, _private_response,
                                  _unavailable_response, _valid_bearer, require_supabase_user)
from polskiflow.auth_views import require_browser_user
from polskiflow.course_navigation import ReadingOrigin, reading_origin, reading_query
from polskiflow.domain.choice_answers import InvalidChoice
from polskiflow.domain.dialogue_flow import InvalidDialogueChoice
from polskiflow.domain.today_activity import lesson_activity
from polskiflow.italian_checkpoint import italian_checkpoint_title
from polskiflow.italian_phrase_cards import phrase_controls, phrases_for, scheduled_phrases
from polskiflow.italian_pilot import (
    ITALIAN_PILOT_ID, italian_pilot_allowed, italian_pilot_copy, italian_pilot_course,
    italian_topic_copy, italian_topic_goal, italian_web_selected,
)
from polskiflow.italian_topic_categories import italian_topic_categories
from polskiflow.package_activity_streak import italian_activity_streak, monthly_activity_insights
from polskiflow.english_course import ENGLISH_COURSE_ID, english_course, english_course_enabled
from polskiflow.package_courses import WEB_DIALOGUE_LIMIT, registered_package


def _resolve_package(course_id):
    if course_id == ENGLISH_COURSE_ID and english_course_enabled():
        return english_course()
    return registered_package(course_id)
from polskiflow.study_review_store import finish_study_lesson, load_study_rows


def _key(request, course):
    return (request.supabase_access_token, request.supabase_user.id, course.id)


def _rows(request, course):
    return load_study_rows(*_key(request, course)) if settings.STUDY_ACCOUNT_SYNC_ENABLED else None


def _run_answer(request, course, activity_id, payload, *, web=False):
    """Report a pass only when the existing scoped store acknowledges it."""
    result = (course.evaluate_web if web else course.evaluate)(activity_id, payload)
    result["completion_saved"] = False
    if result["correct"]:
        if not _save_completion(request, course, activity_id):
            return None
        result["completion_saved"] = True
    return result


def _save_completion(request, course, activity_id):
    row = finish_study_lesson(*_key(request, course), activity_id, timezone.localdate()) if (
        settings.STUDY_ACCOUNT_SYNC_ENABLED
    ) else None
    saved = row is not None and row.completed_on is not None and row.lesson_id == activity_id
    if course.id in {ITALIAN_PILOT_ID, ENGLISH_COURSE_ID}:
        from polskiflow.learning_funnel import observe_lesson_completion

        observe_lesson_completion(course.id, activity_id, acknowledged=saved)
    return saved


def _next_web_lesson(course, activity_id, rows, *, pilot, practice_topic=None):
    done = course.completed(rows, web=True) | {activity_id}
    if practice_topic:
        # Keep an explicit Practice entry within the original topic. The full
        # course's published order still applies to direct and Today links.
        candidates = [
            entry["activity_id"] for entry in practice_topic["activities"]
            if entry["kind"] in _PRACTICE_KINDS
        ]
        index = candidates.index(activity_id)
        ordered = candidates[index + 1:] + candidates[:index]
        next_id = next((candidate for candidate in ordered if candidate not in done), None)
        if next_id:
            return _practice_activity_url(course, next_id, practice_topic["id"])
        return ""
    next_id = course.next_id(done, after=activity_id, web=True)
    return _lesson_url(course.id, next_id, pilot=pilot) if next_id else ""


def _set_browser_continuation(context, course, activity_id, rows, *, pilot, practice_topic):
    context["next_url"] = _next_web_lesson(
        course, activity_id, rows, pilot=pilot, practice_topic=practice_topic,
    )
    if practice_topic and not context["next_url"]:
        context.pop("topic_back_url", None)


def _lesson_url(course_id, activity_id, *, pilot=False):
    if pilot:
        return reverse("italian-pilot-activity", args=(activity_id,))
    return reverse("package-course-lesson", args=(course_id, activity_id))


def _pilot_response(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _detail(course, activity_id, rows, *, web=False):
    return {
        "activity": lesson_activity(course.id, activity_id),
        "title": course.title_for(activity_id),
        "level": course.activities[activity_id]["level"],
        "question": (course.web_question if web else course.question)(activity_id),
        "completed": activity_id in course.completed(rows, web=web),
    }


def package_bootstrap(request, course):
    rows = _rows(request, course)
    if rows is None:
        return _unavailable_response("learner-bootstrap")
    done = course.completed(rows)
    next_id = course.next_id(done)
    tasks = [{
        "id": next_id, "title": course.title_for(next_id), "description": "",
        "activity": lesson_activity(course.id, next_id),
    }] if next_id else []
    return _private_response("learner-bootstrap", {
        "course_id": course.id, "course_kind": "package",
        "profile": {"study_language": course.id, "level": course.level, "course_title": course.localized_title},
        "progress": {"completed_lesson_count": len(done)},
        "today": {"course_id": course.id, "level": course.level, "date": timezone.localdate().isoformat(),
                  "tasks": tasks},
    })


def package_answer(request, course, activity_id, payload):
    if not course.supports_native(activity_id):
        return _error_response("lesson_not_found", "Active lesson was not found", 404)
    try:
        result = _run_answer(request, course, activity_id, payload)
    except InvalidChoice as error:
        return _error_response("validation_error", str(error), 400)
    if result is None:
        return _unavailable_response("native-lesson-answer")
    return _private_response("native-lesson-answer", result)


def package_continuation(request, course, activity_id):
    if not course.supports_native(activity_id):
        return _error_response("lesson_not_found", "Active lesson was not found", 404)
    rows = _rows(request, course)
    if rows is None:
        return _unavailable_response("course-lesson-continuation")
    return _private_response("course-lesson-continuation", course.next_step(activity_id, course.completed(rows)))


@require_safe
@require_supabase_user
def package_activity_api(request, course_id, activity_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    course = _resolve_package(course_id)
    if course is None or not course.supports_native(activity_id):
        return _error_response("lesson_not_found", "Active lesson was not found", 404)
    rows = _rows(request, course)
    if rows is None:
        return _unavailable_response("package-course-lesson")
    return _private_response("package-course-lesson", _detail(course, activity_id, rows))


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def package_lesson(request, course_id, activity_id):
    from polskiflow.study_mode import active_code

    course = _resolve_package(course_id)
    if course is None or active_code(request.supabase_user) != course_id or activity_id not in course.activities:
        raise Http404
    return _browser_lesson(request, course, activity_id)


@never_cache
@require_safe
@require_browser_user
def italian_pilot_home(request):
    if not italian_pilot_allowed(request.supabase_user):
        raise Http404
    return italian_pilot_surface(request, "learn")


@never_cache
@require_safe
@require_browser_user
def italian_pilot_reading(request):
    if not italian_pilot_allowed(request.supabase_user):
        raise Http404
    if not italian_web_selected(request):
        return redirect("study-language-preferences")
    return italian_pilot_surface(request, "reading", selected=True)


@require_browser_user
def english_reading(request):
    from polskiflow.study_mode import active_web_code, private

    if not english_course_enabled() or active_web_code(request) != ENGLISH_COURSE_ID:
        return redirect("learn-hub")
    return private(package_surface(request, english_course(), "reading"))


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def italian_pilot_activity(request, activity_id):
    if not italian_pilot_allowed(request.supabase_user):
        raise Http404
    course = italian_pilot_course()
    if activity_id not in course.activities:
        raise Http404
    return _pilot_response(_browser_lesson(request, course, activity_id, pilot=True))


def italian_pilot_surface(request, surface, *, selected=False):
    from polskiflow.study_mode import private

    response = package_surface(request, italian_pilot_course(), surface, pilot=True, selected=selected)
    return private(_pilot_response(response))


def _browser_lesson(request, course, activity_id, *, pilot=False):
    rows = _rows(request, course)

    selected = pilot and italian_web_selected(request)
    is_active = selected or (not pilot and course.id == ENGLISH_COURSE_ID)
    section = "practice" if is_active and course.activities[activity_id]["kind"] in _PRACTICE_KINDS else "learn"
    context = {
        "course": course, "surface": section,
        **_pilot_context(pilot, section, selected=selected),
    }
    if rows is None:
        return render(request, "package_course.html", {**context, "unavailable": True}, status=503)
    context["lesson"] = _detail(course, activity_id, rows, web=True)
    if is_active and course.is_web_reading(activity_id):
        reading_route = "italian-pilot-reading" if pilot else "english-reading"
        _, context["reading_return"] = reading_origin(
            request.GET,
            lambda source: reverse(reading_route)
            if source == ReadingOrigin("library", course.id) else None,
        )
    if activity_id in phrases_for(course.id) and is_active:
        row = rows.get(activity_id)
        context.update(phrase_activity=activity_id, phrase_controls=phrase_controls(),
                       phrase_is_saved=bool(row and row.completed_on and row.due_on))
    question = context["lesson"]["question"]
    locale = (get_language() or "ru").split("-", 1)[0]
    practice_topic = None
    if is_active:
        for topic in _web_topics(course):
            if any(entry["activity_id"] == activity_id for entry in topic["activities"]):
                topic_back_url = _web_topic_url(section, topic["id"])
                context.update(topic_back_url=topic_back_url, topic_copy=italian_topic_copy(locale))
                if section == "practice" and request.GET.get("practice_topic") == topic["id"]:
                    practice_topic = topic
                    context["practice_return"] = topic_back_url
                break
    labels = {
        "ru": ("Обычный темп", "Медленный темп", "Твоя фраза", "Доступные части"),
        "pl": ("Normalne tempo", "Wolne tempo", "Twoje zdanie", "Dostępne części"),
        "en": ("Normal speed", "Slow speed", "Your sentence", "Available parts"),
    }
    context["audio_normal_label"], context["audio_slow_label"], context["order_selected_label"], context["order_bank_label"] = labels.get(locale, labels["ru"])
    if question.get("dialogue"):
        return _browser_dialogue(request, course, activity_id, context, rows, locale=locale, pilot=pilot,
                                 practice_topic=practice_topic)

    status = 200
    if request.method == "POST":
        if limited := _mutation_rate_limit(request, "answer"):
            return limited
        try:
            if parts := question.get("parts"):
                values = request.POST.getlist("token_order")
                positions = {str(i) for i in range(len(parts))}
                if len(values) == len(parts):
                    context["submitted_order"] = [int(value) if value in positions else None for value in values]
                if (len(values) != len(parts) or any(value not in positions for value in values)
                        or {"answer", "selected_index"} & request.POST.keys()):
                    raise InvalidChoice
                payload = {"token_order": [int(value) for value in values]}
            elif question.get("typed"):
                answers = request.POST.getlist("answer")
                if len(answers) != 1 or {"selected_index", "token_order"} & request.POST.keys():
                    raise InvalidChoice
                payload = {"answer": answers[0]}
                if len(answers[0]) <= question["max_length"]:
                    context["submitted_answer"] = answers[0]
            else:
                selected = request.POST.getlist("selected_index")
                if (len(selected) != 1 or {"answer", "token_order"} & request.POST.keys()
                        or selected[0] not in {str(i) for i in range(len(question["options"]))}):
                    raise InvalidChoice
                payload = {"position": 0, "selected_index": int(selected[0])}
                context["selected"] = payload["selected_index"]
            result = _run_answer(request, course, activity_id, payload, web=True)
        except InvalidChoice:
            status = 400
            if question.get("parts"):
                messages = {
                    "ru": "Используй каждую часть фразы один раз.",
                    "pl": "Użyj każdej części zdania raz.",
                    "en": "Use each phrase part exactly once.",
                }
            elif question.get("typed"):
                messages = {
                    "ru": "Введи короткий ответ.", "pl": "Wpisz krótką odpowiedź.", "en": "Enter a short answer.",
                }
            else:
                messages = {
                    "ru": "Выбери один вариант.", "pl": "Wybierz jedną odpowiedź.", "en": "Choose one answer.",
                }
            context["invalid"] = messages.get(locale, messages["ru"])
        else:
            if result is None:
                status = 503
                context["unavailable"] = True
            else:
                context["result"] = result
                if result["completion_saved"]:
                    _set_browser_continuation(
                        context, course, activity_id, rows, pilot=pilot, practice_topic=practice_topic,
                    )
    if parts := question.get("parts"):
        context["order_slots"] = context.pop("submitted_order", [None] * len(parts))
    response = render(request, "package_course.html", context, status=status)
    if result := context.get("result"):
        from polskiflow.package_mistakes import clear_package_mistake, record_package_mistake

        if result.get("correct"):
            clear_package_mistake(request, response, course.id, activity_id, account_rows=rows)
        else:
            record_package_mistake(request, response, course.id, activity_id, account_rows=rows)
    return response


def _browser_dialogue(request, course, activity_id, context, rows, *, locale, pilot, practice_topic):
    copy = {
        "ru": ("Ответить", "Выбери один ответ.", "Не удалось сохранить результат. Попробуй ещё раз."),
        "pl": ("Odpowiedz", "Wybierz jedną odpowiedź.", "Nie udało się zapisać wyniku. Spróbuj ponownie."),
        "en": ("Reply", "Choose one reply.", "The result wasn’t saved. Try again."),
    }.get(locale)
    if copy is None:
        copy = ("Reply", "Choose one reply.", "The result wasn’t saved. Try again.")
    context["dialogue_reply"], invalid_copy, save_error_copy = copy
    path = []
    outcome = course.web_dialogue(activity_id, path)
    status = 200
    if request.method == "POST":
        if limited := _mutation_rate_limit(request, "answer"):
            return limited
        prior = request.POST.getlist("dialogue_path")
        selected = request.POST.getlist("dialogue_reply")
        try:
            if (len(prior) >= WEB_DIALOGUE_LIMIT or len(selected) != 1
                    or set(request.POST) - {"csrfmiddlewaretoken", "dialogue_path", "dialogue_reply"}):
                raise InvalidDialogueChoice
            turn = course.web_dialogue(activity_id, prior)
            if turn["status"] != "continue":
                raise InvalidDialogueChoice
            outcome, path = turn, prior
            reply = course.web_dialogue(activity_id, path + selected)
        except InvalidDialogueChoice:
            context["invalid"] = invalid_copy
            status = 400
        else:
            if reply["status"] == "continue":
                outcome, path = reply, path + selected
            elif reply["status"] == "miss":
                context["dialogue_feedback"] = reply
            elif _save_completion(request, course, activity_id):
                context["dialogue_feedback"] = reply
                context["result"] = {"completion_saved": True, "explanation": reply["explanation"]}
                _set_browser_continuation(
                    context, course, activity_id, rows, pilot=pilot, practice_topic=practice_topic,
                )
            else:
                context["invalid"] = save_error_copy
                context["dialogue_selected"] = selected[0]
                status = 503
    context["dialogue_turn"] = outcome["turn"]
    context["dialogue_path"] = path
    return render(request, "package_course.html", context, status=status)


_PRACTICE_KINDS = {"listening_gap", "phrase_builder", "roleplay"}


def _pilot_context(pilot, surface, *, selected=False):
    if not pilot:
        return {}
    section = "learn" if surface == "reading" else surface if surface != "progress" else ""
    return {"pilot": italian_pilot_copy(selected=selected), "navigation_section_override": section}


def _web_topics(course):
    return [topic for level in course.catalog.as_dict()["levels"] for topic in level["topics"]]


def _web_topic_url(surface, topic_id):
    route = "practice-hub" if surface == "practice" else "learn-hub"
    return f"{reverse(route)}?topic={topic_id}#package-topic-{topic_id}"


def _practice_activity_url(course, activity_id, topic_id):
    return _lesson_url(course.id, activity_id, pilot=(course.id == ITALIAN_PILOT_ID)) + "?" + urlencode({"practice_topic": topic_id})


def _web_topic_groups(course, state, locale, surface, open_topic):
    # Project the existing catalogue onto visible activities; keep its order and IDs.
    by_id = {item["id"]: item for item in state}
    groups = []
    for topic in _web_topics(course):
        topic_id = topic["id"]
        activities = [by_id[key] for entry in topic["activities"]
                      if (key := entry["activity_id"]) in by_id]
        if activities:
            if surface == "practice":
                activities = [{**item, "url": _practice_activity_url(course, item["id"], topic_id)}
                              for item in activities]
            has_practice = any(course.activities[item["id"]]["kind"] in _PRACTICE_KINDS for item in activities)
            groups.append({
                "id": topic_id, "title": topic["title"].get(locale, topic["title"]["ru"]),
                "activities": activities, "done": sum(item["completed"] for item in activities),
                "goal": italian_topic_goal(topic_id, locale), "open": topic_id == open_topic,
                "practice_url": _web_topic_url("practice", topic_id) if surface == "learn" and has_practice else "",
            })
    return groups


def package_surface(request, course, surface, *, pilot=False, selected=False):
    from polskiflow.package_level import package_course_level

    rows = _rows(request, course)
    done = course.completed(rows or {}, web=True)
    selected_course_level = package_course_level(request, course.id) if course.id in {"it-pilot", "en"} else ""
    next_id = course.next_id(done, web=True)
    state = [
        {"id": key, "title": course.title_for(key), "url": _lesson_url(course.id, key, pilot=pilot),
         "level": course.activities[key]["level"],
         "completed": key in done, "completed_on": rows[key].completed_on if key in done else None}
        for key in course.activities
    ]
    all_state = state
    completed_count, activity_count = len(done), len(state)
    level_next = (
        next((item for item in state if item["level"] == selected_course_level and not item["completed"]), None)
        if selected_course_level else None
    )
    next_lesson = level_next or next((item for item in state if item["id"] == next_id), None)
    if surface == "reading":
        state = [item for item in state if course.is_web_reading(item["id"])]
        for item in state:
            if pilot or course.id == ENGLISH_COURSE_ID:
                item["url"] += reading_query(origin=ReadingOrigin("library", course.id))
        level_next = next((item for item in state if item["level"] == selected_course_level and not item["completed"]), None) if selected_course_level else None
        next_lesson = level_next or next((item for item in state if not item["completed"]), None)
        completed_count, activity_count = sum(item["completed"] for item in state), len(state)
    elif surface == "practice":
        state = [item for item in state if course.activities[item["id"]]["kind"] in _PRACTICE_KINDS]
        level_next = next((item for item in state if item["level"] == selected_course_level and not item["completed"]), None) if selected_course_level else None
        next_lesson = level_next or next((item for item in state if not item["completed"]), None)
        completed_count, activity_count = sum(item["completed"] for item in state), len(state)
    progress_period = "30"
    progress_page = 1
    has_previous = False
    has_next = False
    if surface == "progress":
        from polskiflow.history_views import _drill_level, _drill_meta

        completed_items = [item for item in state if item["completed"]]
        if rows:
            for key, row in rows.items():
                if row.completed_on and key.startswith(("drill-", "word-")):
                    title, url, _ = _drill_meta(key)
                    completed_items.append({
                        "id": key,
                        "title": title,
                        "url": url,
                        "level": _drill_level(key, selected_course_level or "A1"),
                        "completed": True,
                        "completed_on": row.completed_on,
                    })
        state = sorted(completed_items, key=lambda item: item["completed_on"], reverse=True)
        raw_period = request.GET.get("period", "30")
        if raw_period in {"7", "30", "90", "all"}:
            progress_period = raw_period
        if progress_period != "all":
            cutoff_days = int(progress_period)
            today_ref = timezone.localdate()
            state = [item for item in state if (today_ref - item["completed_on"]).days < cutoff_days]
        try:
            progress_page = max(1, int(request.GET.get("page", "1")))
        except ValueError:
            progress_page = 1
        page_size = 20
        start_idx = (progress_page - 1) * page_size
        has_previous = progress_page > 1
        has_next = len(state) > start_idx + page_size
        state = state[start_idx:start_idx + page_size]
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    if pilot and selected and surface in {"learn", "reading", "practice"} and selected_course_level in course.web_levels:
        open_topic = request.GET.get("topic")
        it_levels = [selected_course_level]
        if open_topic:
            for topic in _web_topics(course):
                if topic["id"] == open_topic:
                    for entry in topic["activities"]:
                        act = course.activities.get(entry["activity_id"])
                        if act and act["level"] not in it_levels:
                            it_levels.append(act["level"])
                    break
        state = [item for item in state if item["level"] in it_levels]
        completed_count, activity_count = sum(item["completed"] for item in state), len(state)
    topic_groups = _web_topic_groups(course, state, locale, surface, request.GET.get("topic")) if (
        pilot and selected and surface in {"learn", "reading", "practice"} and rows is not None
    ) else []
    review, streak = {}, None
    if rows is not None and (selected or not pilot):
        today = timezone.localdate()
        if (selected or course.id == ENGLISH_COURSE_ID) and surface in {"today", "practice", "progress"}:
            scheduled = scheduled_phrases(rows, course.id)
            review = {"phrase_controls": phrase_controls(), "has_saved_phrases": bool(scheduled),
                      "phrase_due_count": sum(due <= today for due, _ in scheduled)}
        if surface in {"today", "progress"}:
            # First completions are stable receipts; latest-review dates are not a day journal.
            completion_dates = [
                rows[key].completed_on for key in done
            ] + [
                row.completed_on for key, row in rows.items()
                if row.completed_on and key.startswith(("drill-", "word-"))
            ]
            streak = italian_activity_streak(completion_dates, today)
    level_groups = []
    if not pilot and surface in {"learn", "practice", "reading"} and len(course.web_levels) > 1:
        preferred_level = selected_course_level or package_course_level(request, course.id)
        open_topic = request.GET.get("topic")
        levels_to_show = (
            [selected_course_level]
            if selected_course_level and selected_course_level in course.web_levels
            else list(course.web_levels)
        )
        if open_topic:
            for topic in _web_topics(course):
                if topic["id"] == open_topic:
                    topic_levels = {
                        a["level"]
                        for e in topic["activities"]
                        if (a := course.activities.get(e["activity_id"])) and a["level"] in course.web_levels
                    }
                    for lvl in topic_levels:
                        if lvl not in levels_to_show:
                            levels_to_show.append(lvl)
                    break
        state = [item for item in state if item["level"] in levels_to_show]
        completed_count, activity_count = sum(item["completed"] for item in state), len(state)
        by_id = {item["id"]: item for item in state}
        for level in levels_to_show:
            topics_in_level = []
            for topic in _web_topics(course):
                if not any((a := course.activities.get(e["activity_id"])) and a["level"] == level for e in topic["activities"]):
                    continue
                acts = [by_id[key] for e in topic["activities"] if (key := e["activity_id"]) in by_id]
                if acts:
                    raw_goal = topic.get("goal") or {}
                    topics_in_level.append({
                        "id": topic["id"],
                        "title": topic["title"].get(locale, topic["title"]["ru"]),
                        "goal": raw_goal.get(locale, raw_goal.get("ru", "")) if isinstance(raw_goal, dict) else "",
                        "activities": acts,
                        "done": sum(a["completed"] for a in acts),
                        "open": topic["id"] == open_topic,
                    })
            level_acts = [item for item in state if item["level"] == level]
            level_groups.append({
                "level": level,
                "activities": level_acts,
                "topics": topics_in_level,
                "done": sum(a["completed"] for a in level_acts),
                "open": (level == preferred_level and not open_topic) or any(t["open"] for t in topics_in_level),
            })
    display_level = selected_course_level or (next_lesson["level"] if next_lesson else course.level)
    level_items = [item for item in all_state if item["level"] == display_level]
    level_completed = sum(item["completed"] for item in level_items)
    level_total = len(level_items)
    level_percent = round(level_completed * 100 / level_total) if level_total else 0
    today_date = timezone.localdate()
    extra_completion_dates = [
        row.completed_on for key, row in (rows or {}).items()
        if row.completed_on and key.startswith(("drill-", "word-"))
    ]
    weekly_dates = {
        item["completed_on"] for item in all_state
        if item["completed_on"] and (today_date - item["completed_on"]).days < 7
    } | {
        d for d in extra_completion_dates if (today_date - d).days < 7
    }
    weekly_active_days = len(weekly_dates)
    weekly_completed = sum(
        1 for item in all_state
        if item["completed_on"] and (today_date - item["completed_on"]).days < 7
    ) + sum(1 for d in extra_completion_dates if (today_date - d).days < 7)
    monthly_entries = [
        (item["completed_on"], course.activities[item["id"]]["kind"])
        for item in all_state if item["completed_on"]
    ] + [
        (d, "practice") for d in extra_completion_dates
    ]
    monthly = monthly_activity_insights(
        monthly_entries,
        today_date,
        locale=locale,
    ) if surface == "progress" else None
    from polskiflow.package_mistakes import load_package_mistakes

    package_mistake_count = len(load_package_mistakes(request, course.id, account_rows=rows)) if surface in {"today", "practice"} else 0
    return render(request, "package_course.html", {
        "course": course, "surface": surface, "unavailable": rows is None,
        "display_level": display_level,
        "selected_level": display_level,
        "level_groups": level_groups,
        "package_mistake_count": package_mistake_count,
        **review, "streak": streak,
        "checkpoint_title": italian_checkpoint_title() if pilot and selected and surface == "practice" else "",
        "activities": state, "next_lesson": next_lesson,
        "period": progress_period, "page": progress_page,
        "has_previous": has_previous, "has_next": has_next,
        "topic_categories": italian_topic_categories(topic_groups, locale),
        "topic_copy": italian_topic_copy(locale) if pilot and selected else None,
        "completed_count": completed_count, "activity_count": activity_count,
        "progress_percent": round(completed_count * 100 / activity_count) if activity_count else 0,
        "level_completed": level_completed, "level_total": level_total, "level_percent": level_percent,
        "weekly_active_days": weekly_active_days, "weekly_completed": weekly_completed,
        "monthly": monthly,
        **_pilot_context(pilot, surface, selected=selected),
    }, status=503 if pilot and rows is None else 200)
