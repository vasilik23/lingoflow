"""Shared browser/Expo execution of a registered portable choice course."""
from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from polskiflow.api_views import (_error_response, _mutation_rate_limit, _private_response,
                                  _unavailable_response, _valid_bearer, require_supabase_user)
from polskiflow.auth_views import require_browser_user
from polskiflow.domain.choice_answers import InvalidChoice
from polskiflow.domain.today_activity import lesson_activity
from polskiflow.package_courses import registered_package
from polskiflow.study_review_store import finish_study_lesson, load_study_rows


def _key(request, course):
    return (request.supabase_access_token, request.supabase_user.id, course.id)


def _rows(request, course):
    return load_study_rows(*_key(request, course)) if settings.STUDY_ACCOUNT_SYNC_ENABLED else None


def _run_answer(request, course, activity_id, payload):
    """Report a pass only when the existing scoped store acknowledges it."""
    result = course.evaluate(activity_id, payload)
    result["completion_saved"] = False
    if result["correct"]:
        row = finish_study_lesson(*_key(request, course), activity_id, timezone.localdate()) if (
            settings.STUDY_ACCOUNT_SYNC_ENABLED
        ) else None
        if row is None or row.completed_on is None or row.lesson_id != activity_id:
            return None
        result["completion_saved"] = True
    return result


def _lesson_url(course_id, activity_id):
    return reverse("package-course-lesson", args=(course_id, activity_id))


def _detail(course, activity_id, rows):
    return {
        "activity": lesson_activity(course.id, activity_id),
        "title": course.title_for(activity_id),
        "level": course.level,
        "question": course.question(activity_id),
        "completed": activity_id in course.completed(rows),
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
    if activity_id not in course.activities:
        return _error_response("lesson_not_found", "Active lesson was not found", 404)
    try:
        result = _run_answer(request, course, activity_id, payload)
    except InvalidChoice as error:
        return _error_response("validation_error", str(error), 400)
    if result is None:
        return _unavailable_response("native-lesson-answer")
    return _private_response("native-lesson-answer", result)


def package_continuation(request, course, activity_id):
    if activity_id not in course.activities:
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
    course = registered_package(course_id)
    if course is None or activity_id not in course.activities:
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

    course = registered_package(course_id)
    if course is None or active_code(request.supabase_user) != course_id or activity_id not in course.activities:
        raise Http404
    rows = _rows(request, course)
    if rows is None:
        return render(request, "package_course.html", {"unavailable": True, "course": course}, status=503)
    context = {"course": course, "lesson": _detail(course, activity_id, rows)}
    status = 200
    if request.method == "POST":
        if limited := _mutation_rate_limit(request, "answer"):
            return limited
        selected = request.POST.getlist("selected_index")
        try:
            if len(selected) != 1 or selected[0] not in {str(i) for i in range(len(context["lesson"]["question"]["options"]))}:
                raise InvalidChoice
            result = _run_answer(request, course, activity_id, {"position": 0, "selected_index": int(selected[0])})
        except InvalidChoice:
            status = 400
            context["invalid"] = {
                "ru": "Выбери один вариант.", "pl": "Wybierz jedną odpowiedź.", "en": "Choose one answer.",
            }.get((get_language() or "ru").split("-", 1)[0], "Выбери один вариант.")
        else:
            if result is None:
                status = 503
                context["unavailable"] = True
            else:
                context["result"] = result
                context["selected"] = int(selected[0])
                if result["completion_saved"]:
                    next_id = course.next_id(course.completed(rows) | {activity_id}, after=activity_id)
                    context["next_url"] = _lesson_url(course.id, next_id) if next_id else ""
    return render(request, "package_course.html", context, status=status)


def package_surface(request, course, surface):
    rows = _rows(request, course)
    done = course.completed(rows or {})
    next_id = course.next_id(done)
    state = [
        {"id": key, "title": course.title_for(key), "url": _lesson_url(course.id, key),
         "completed": key in done}
        for key in course.activities
    ]
    return render(request, "package_course.html", {
        "course": course, "surface": surface, "unavailable": rows is None,
        "activities": state, "next_lesson": next((item for item in state if item["id"] == next_id), None),
    })
