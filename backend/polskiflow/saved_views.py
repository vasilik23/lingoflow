"""Saved-learning web surface."""

from functools import partial
from urllib.parse import urlencode, urlsplit, urlunsplit

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from polskiflow.auth_views import require_browser_user
from polskiflow.learning.models import Lesson, ReadingText
from polskiflow.lesson_bookmark_store import load_lesson_bookmarks, set_lesson_bookmark
from polskiflow.parallel_reads import parallel_reads
from polskiflow.reading_bookmark_store import load_reading_bookmarks
from polskiflow.study_mode import active_web_code


def _resolve_multicourse_lessons(course_code: str, lesson_ids: set[str]) -> list[dict]:
    prefix = f"{course_code}:"
    raw_ids = {lid[len(prefix):] for lid in lesson_ids if lid.startswith(prefix)}
    if not raw_ids:
        return []
    items = []
    if course_code == "es":
        from polskiflow.spanish_lessons import LESSONS

        for lesson in LESSONS:
            if lesson.id in raw_ids:
                items.append({
                    "id": f"{prefix}{lesson.id}",
                    "title": lesson.localized()["title"],
                    "level": lesson.level,
                    "minutes": 5,
                    "href": reverse(lesson.route),
                })
        return items
    from polskiflow.english_course import ENGLISH_COURSE_ID, english_course
    from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course

    is_pilot = course_code == ITALIAN_PILOT_ID
    course = italian_pilot_course() if is_pilot else english_course()
    for activity_id, activity in course.activities.items():
        if activity_id in raw_ids:
            href = (
                reverse("italian-pilot-activity", args=(activity_id,))
                if is_pilot
                else reverse("package-course-lesson", args=(ENGLISH_COURSE_ID, activity_id))
            )
            items.append({
                "id": f"{prefix}{activity_id}",
                "title": course.title_for(activity_id),
                "level": activity["level"],
                "minutes": 5,
                "href": href,
            })
    return items


@require_browser_user
@require_GET
def saved_learning(request: HttpRequest) -> HttpResponse:
    course_code = active_web_code(request)
    token, owner = request.supabase_access_token, request.supabase_user.id
    lesson_ids, reading_ids = parallel_reads(
        partial(load_lesson_bookmarks, token, owner),
        partial(load_reading_bookmarks, token, owner),
    )
    available = lesson_ids is not None and reading_ids is not None
    if course_code != "pl":
        course_lessons = _resolve_multicourse_lessons(course_code, lesson_ids or set())
        return render(
            request,
            "saved.html",
            {
                "saved_lessons": [],
                "saved_course_lessons": course_lessons,
                "saved_readings": [],
                "saved_available": available,
            },
        )
    lessons = list(
        Lesson.objects.filter(
            id__in=lesson_ids or (), is_active=True, topic__is_active=True, topic__course__is_active=True
        )
        .select_related("topic__course")
        .order_by("topic__course__position", "topic__position", "position", "id")
    )
    readings = list(
        ReadingText.objects.filter(id__in=reading_ids or (), is_active=True)
        .order_by("level", "position", "id")
    )
    return render(
        request,
        "saved.html",
        {
            "saved_lessons": lessons,
            "saved_course_lessons": [],
            "saved_readings": readings,
            "saved_available": available,
        },
    )


@require_POST
@require_browser_user
def toggle_lesson_bookmark(request: HttpRequest, lesson_id: str) -> HttpResponse:
    course_code = active_web_code(request)
    if course_code == "pl":
        if not Lesson.objects.filter(id=lesson_id, is_active=True, topic__is_active=True, topic__course__is_active=True).exists():
            raise Http404
        stored_id = lesson_id
    else:
        stored_id = lesson_id if lesson_id.startswith(f"{course_code}:") else f"{course_code}:{lesson_id}"
    saved = request.POST.get("saved") == "1"
    ok = set_lesson_bookmark(request.supabase_access_token, request.supabase_user.id, stored_id, saved)
    candidate = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(candidate, {request.get_host()}, require_https=request.is_secure()):
        candidate = "/saved/" if not saved else (f"/lesson/{lesson_id}/" if course_code == "pl" else reverse("learn-hub"))
    if not ok:
        parts = urlsplit(candidate)
        query = f"{parts.query}&bookmark_error=1" if parts.query else "bookmark_error=1"
        candidate = urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))
    return redirect(candidate)
