"""Polish course catalog, B1 exam prep, and study-language hub views."""

from functools import partial
from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language, gettext

from polskiflow import auth_views, study_mode
from polskiflow.auth_views import _no_store, require_browser_user, select_cefr_level
from polskiflow.content import course_topics
from polskiflow.domain.b1_exam_prep import (
    attach_b1_mock_trends,
    build_b1_exam_prep,
    build_b1_module_results,
    overlay_latest_b1_mock,
)
from polskiflow.domain.course_catalog import (
    COMPLETION_FILTERS,
    DURATION_FILTERS,
    LESSON_KINDS,
    filter_course_topics,
)
from polskiflow.domain.topic_journeys import journey
from polskiflow.lesson_bookmark_store import load_lesson_bookmarks
from polskiflow.parallel_reads import parallel_reads
from polskiflow.study_languages import study_languages_context


@require_browser_user
def learn_hub(request: HttpRequest) -> HttpResponse:
    """Open the Polish course; the Spanish study surface is handled by middleware."""
    return _no_store(redirect("course"))


@require_browser_user
def study_languages(request: HttpRequest) -> HttpResponse:
    """List available languages, or open the active course selector."""
    if study_mode.enabled():
        return _no_store(redirect("study-language-preferences"))
    return _no_store(render(request, "study_languages.html", {
        "language_picker": study_languages_context(),
    }))


@require_browser_user
def b1_exam_prep(request: HttpRequest) -> HttpResponse:
    """Show an honest study surface aligned with the official adult B1 format."""
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, mock_attempts = parallel_reads(
        partial(auth_views.load_dashboard_progress, token, owner, fallback_name),
        partial(auth_views.load_b1_mock_attempts, token, owner, limit=8),
    )
    module_results = build_b1_module_results(
        dashboard.recent_completion_results if dashboard.available else (), auth_views.tasks()
    )
    latest_mock = mock_attempts[0] if mock_attempts else None
    module_results = overlay_latest_b1_mock(module_results, latest_mock)
    module_results = attach_b1_mock_trends(module_results, mock_attempts or [])
    return render(
        request,
        "b1_exam_prep.html",
        {
            "selected_level": "B1",
            "exam_prep": build_b1_exam_prep(auth_views.timezone.localdate(), module_results),
            "b1_mode": request.GET.get("mode") if request.GET.get("mode") in {"today", "skill"} else "",
            "open_results": request.GET.get("results") == "1",
            "module_results": module_results,
            "results_available": dashboard.available or mock_attempts is not None,
            "has_mock_result": latest_mock is not None,
            "polish_exam_goal": request.supabase_user.polish_exam_goal,
            "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
        },
    )


@require_browser_user
def course(request: HttpRequest) -> HttpResponse:
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, lesson_bookmarks = parallel_reads(
        partial(auth_views.load_dashboard_progress, token, owner, fallback_name),
        partial(load_lesson_bookmarks, token, owner),
    )
    selected_level = select_cefr_level(request, dashboard.level)
    all_topics = course_topics()

    def count_label(count: int, forms: tuple[str, str, str]) -> str:
        if count % 10 == 1 and count % 100 != 11:
            suffix = forms[0]
        elif count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
            suffix = forms[1]
        else:
            suffix = forms[2]
        return f"{count} {suffix}"

    level_topics = [topic for topic in all_topics if topic["level"] == selected_level]
    from polskiflow.unit_checkpoints import checkpoint_links, course_units

    units = course_units("pl", selected_level, topics=level_topics)
    checkpoints = checkpoint_links(request, "pl", selected_level, units)
    for position, topic in enumerate(level_topics, 1):
        topic["course_position"] = position
        pilot = journey(topic['id'], get_language())
        topic['journey'] = pilot if pilot and set(pilot['lessons']) <= {item['id'] for item in topic['lessons']} else None
        completed_count = 0
        next_lesson = None
        for lesson in topic["lessons"]:
            lesson["completed"] = lesson["id"] in dashboard.all_completed_lesson_ids
            lesson["saved"] = lesson["id"] in (lesson_bookmarks or set())
            if lesson["completed"]:
                completed_count += 1
            elif next_lesson is None:
                next_lesson = lesson
        lesson_count = len(topic["lessons"])
        topic["completed_count"] = completed_count
        topic["lesson_count"] = lesson_count
        topic["progress_percent"] = round(completed_count / lesson_count * 100)
        topic["next_lesson"] = next_lesson
        topic["completed"] = completed_count == lesson_count
    filters = {
        "q": request.GET.get("q", "").strip()[:120],
        "topic": request.GET.get("topic", ""),
        "kind": request.GET.get("kind", ""),
        "duration": request.GET.get("duration", ""),
        "completion": request.GET.get("completion", ""),
    }
    valid_topic_ids = {topic["id"] for topic in level_topics}
    if filters["topic"] not in valid_topic_ids:
        filters["topic"] = ""
    if filters["kind"] not in LESSON_KINDS:
        filters["kind"] = ""
    if filters["duration"] not in DURATION_FILTERS:
        filters["duration"] = ""
    if filters["completion"] not in COMPLETION_FILTERS:
        filters["completion"] = ""
    topics = filter_course_topics(
        level_topics,
        query=filters["q"],
        topic_id=filters["topic"],
        kind=filters["kind"],
        duration=filters["duration"],
        completion=filters["completion"],
        localize=gettext,
    )
    default_topic = next(
        (topic for topic in topics if not topic["completed"]),
        topics[0] if topics else None,
    )
    requested_topic_id = request.GET.get("show")
    active_topic = next(
        (topic for topic in topics if topic["id"] == requested_topic_id),
        default_topic,
    )
    active_topic_id = active_topic["id"] if active_topic else ""
    active_filters = {key: value for key, value in filters.items() if value}
    course_path = reverse("course")
    course_topic_index = [
        {
            "id": topic["id"],
            "title": topic["title"],
            "href": f'{course_path}?{urlencode({**active_filters, "level": selected_level, "show": topic["id"]})}#topic-{topic["id"]}',
        }
        for topic in topics
    ]
    catalog_filter_count = len(active_filters)
    catalog_filters_active = bool(active_filters)
    course_resume = (
        {"lesson": active_topic["next_lesson"], "topic": active_topic["title"]}
        if dashboard.available and not catalog_filters_active and active_topic and active_topic["next_lesson"]
        else None
    )
    result_lesson_count = sum(len(topic["lessons"]) for topic in topics)
    return render(
        request,
        "course.html",
        {
            "dashboard": dashboard,
            "course_topics": topics,
            "course_topic_index": course_topic_index,
            "course_checkpoints": checkpoints if not catalog_filters_active else [],
            "active_topic_id": active_topic_id,
            "course_resume": course_resume,
            "catalog_filters_active": catalog_filters_active,
            "catalog_filter_count": catalog_filter_count,
            "selected_level": selected_level,
            "diagnostic_level_applied": request.GET.get("diagnostic") == "applied",
            "catalog_filters": filters,
            "catalog_topic_options": level_topics,
            "catalog_kind_options": LESSON_KINDS.items(),
            "catalog_result_topic_label": count_label(
                len(topics), ("тема", "темы", "тем")
            ),
            "catalog_result_lesson_label": count_label(
                result_lesson_count, ("урок", "урока", "уроков")
            ),
            "lesson_bookmarks_available": lesson_bookmarks is not None,
        },
    )
