"""Read the saved outcome and one course-aware next step without writing progress."""

from collections import defaultdict
from functools import partial

from django.utils import timezone
from django.views.decorators.http import require_safe

from polskiflow.api_views import _error_response, _private_response, _unavailable_response, _valid_bearer, require_supabase_user
from polskiflow.content import lesson_navigation, reading_texts, task
from polskiflow.domain.lesson_continuation import continuation, material, next_mission_after
from polskiflow.domain.lesson_followup import latest_completions, lesson_followup
from polskiflow.learning.templatetags.ui import ui_text
from polskiflow.package_courses import registered_package
from polskiflow.parallel_reads import parallel_reads
from polskiflow.progress_store import load_latest_lesson_completion
from polskiflow.spanish_interactive import interactive_storage_key, next_lesson_drill
from polskiflow.spanish_lessons import BY_ID as MISSIONS, LESSONS
from polskiflow.spanish_reading import BY_ID as READINGS, READING_BY_MISSION, reading_storage_key
from polskiflow.study_review_store import load_study_rows


@require_safe
@require_supabase_user
def course_lesson_continuation_v1(request, course_id, lesson_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if package := registered_package(course_id):
        from polskiflow.package_course_views import package_continuation

        return package_continuation(request, package, lesson_id)
    resolver = {"pl": _polish, "es": _spanish}.get(course_id)
    if resolver is None:
        return _not_found()
    return resolver(request, lesson_id)


def _not_found():
    return _error_response("lesson_not_found", "Active lesson was not found", 404)


def _snapshot(course, lesson_id, completed, target=None):
    return _private_response(
        "course-lesson-continuation",
        continuation(course, lesson_id, completed=completed, next_material=target),
    )


def _polish(request, lesson_id):
    lesson = task(lesson_id)
    if lesson is None:
        return _not_found()
    owner = request.supabase_user
    read_completion = partial(load_latest_lesson_completion, request.supabase_access_token, owner.id)
    navigation = lesson_navigation(lesson_id)
    next_lesson = (navigation or {}).get("next_lesson")
    if next_lesson:
        current, following = parallel_reads(partial(read_completion, lesson_id), partial(read_completion, next_lesson["id"]))
    else:
        current, following = read_completion(lesson_id), None
    if not current.available:
        return _unavailable_response("course-lesson-continuation")
    if current.row is None:
        return _snapshot("pl", lesson_id, False)

    today = timezone.now().date()
    latest = latest_completions([current.row], today).get(lesson_id, {})
    suggestion = lesson_followup(lesson, navigation, latest.get("cards_known"), latest.get("cards_total"), today)
    candidate = suggestion["lesson"]
    if suggestion["kind"] == "repeat":
        target = material("pl", lesson_id, "lesson", ui_text(candidate["title"]), repeat=True)
    elif candidate and following and following.available and following.row is None:
        target = material("pl", candidate["id"], "lesson", ui_text(candidate["title"]))
    elif navigation and not candidate:
        reading = next((row for row in reading_texts() if row["topic_id"] == navigation["topic_id"]), None)
        target = material("pl", f"reading-{reading['id']}", "reading", ui_text(reading["title"])) if reading else None
    else:
        target = None
    return _snapshot("pl", lesson_id, True, target)


def _spanish(request, lesson_id):
    lesson = MISSIONS.get(lesson_id)
    if lesson is None:
        return _not_found()
    owner = request.supabase_user
    rows = load_study_rows(request.supabase_access_token, owner.id, "es")
    if rows is None:
        return _unavailable_response("course-lesson-continuation")
    done = {key for key, row in rows.items() if row.completed_on is not None}
    if lesson_id not in done:
        return _snapshot("es", lesson_id, False)

    if drill := next_lesson_drill(lesson, done):
        kind = drill["kind"]
        target = material("es", interactive_storage_key(lesson_id, kind), "drill", drill["title"],
                          lesson_id=lesson_id, variant=kind)
    elif ((reading_id := READING_BY_MISSION.get(lesson_id)) in READINGS
          and reading_storage_key(reading_id) not in done):
        target = material("es", f"reading-{reading_id}", "reading", READINGS[reading_id].localized()["title"])
    else:
        groups = defaultdict(list)
        for mission in LESSONS:
            completed = mission.id in done
            groups[mission.level].append({"id": mission.id, "progress_started": completed, "completed": completed})
        next_row = next_mission_after(lesson, groups, owner.spanish_level)
        next_lesson = MISSIONS[next_row["id"]] if next_row else None
        target = material("es", next_lesson.id, "lesson", next_lesson.localized()["title"]) if next_lesson else None
    return _snapshot("es", lesson_id, True, target)
