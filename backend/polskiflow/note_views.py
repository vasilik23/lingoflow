"""Searchable web library for owner-scoped lesson notes."""

import re
from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from polskiflow.auth_views import require_browser_user
from polskiflow.learning.models import Lesson
from polskiflow.lesson_note_store import load_lesson_notes, save_lesson_note


def _note_preview(body: str, query: str, limit: int = 150) -> str:
    """Keep long notes scannable and expose matching text, not just their start."""
    body = " ".join(body.split())
    match = re.search(re.escape(query), body, re.IGNORECASE) if query else None
    start = max(0, match.start() - 24) if match and match.end() > limit else 0
    end = start + limit
    if start and body[start - 1] != " ":
        cut = body.find(" ", start, match.start())
        if cut != -1:
            start = cut + 1
    if end < len(body):
        cut = body.rfind(" ", start, end)
        if cut > start and (not match or cut >= match.end()):
            end = cut
    return ("…" if start else "") + body[start:end].strip() + ("…" if end < len(body) else "")


def _resolve_multicourse_notes(course_code: str, rows: list[dict], query: str) -> tuple[list[dict], int]:
    from polskiflow.saved_views import _resolve_multicourse_lessons

    prefix = f"{course_code}:"
    course_rows = [row for row in rows if isinstance(row, dict) and str(row.get("lesson_id", "")).startswith(prefix)]
    if not course_rows:
        return [], 0
    resolved = {
        item["id"]: item
        for item in _resolve_multicourse_lessons(course_code, {row["lesson_id"] for row in course_rows})
    }
    needle = query.casefold()
    items = []
    total_count = 0
    for row in course_rows:
        meta = resolved.get(row["lesson_id"])
        if not meta:
            continue
        total_count += 1
        haystack = " ".join((row["body"], meta["title"], meta["level"])).casefold()
        if needle and needle not in haystack:
            continue
        items.append({
            "lesson": None,
            "title": meta["title"],
            "subtitle": meta["level"],
            "href": meta["href"],
            "delete_id": meta["id"],
            "body": row["body"],
            "preview": _note_preview(row["body"], query),
            "updated_at": row.get("updated_at"),
        })
    return items, total_count


@require_browser_user
@require_GET
def lesson_notes(request: HttpRequest) -> HttpResponse:
    from polskiflow.study_mode import active_web_code

    course_code = active_web_code(request)
    query = request.GET.get("q", "").strip()[:80]
    rows = load_lesson_notes(request.supabase_access_token, request.supabase_user.id)
    if course_code != "pl":
        items, total_count = _resolve_multicourse_notes(course_code, rows or [], query)
        return render(request, "notes.html", {"notes": items, "notes_available": rows is not None, "query": query, "total_count": total_count})
    lessons = {
        lesson.id: lesson
        for lesson in Lesson.objects.filter(
            id__in={row["lesson_id"] for row in rows or ()},
            is_active=True,
            topic__is_active=True,
            topic__course__is_active=True,
        ).select_related("topic__course")
    }
    items = []
    total_count = 0
    needle = query.casefold()
    for row in rows or ():
        lesson = lessons.get(row["lesson_id"])
        if lesson is None:
            continue
        total_count += 1
        haystack = " ".join((row["body"], lesson.plan_title, lesson.topic.title, lesson.topic.course.level)).casefold()
        if needle and needle not in haystack:
            continue
        items.append({"lesson": lesson, "body": row["body"], "preview": _note_preview(row["body"], query), "updated_at": row.get("updated_at")})
    return render(request, "notes.html", {"notes": items, "notes_available": rows is not None, "query": query, "total_count": total_count})


@require_POST
@require_browser_user
def delete_lesson_note(request: HttpRequest, lesson_id: str) -> HttpResponse:
    saved = save_lesson_note(request.supabase_access_token, request.supabase_user.id, lesson_id, "")
    params = {"status": "deleted" if saved else "error"}
    if query := request.POST.get("q", "").strip()[:80]:
        params["q"] = query
    return redirect(f"{reverse('lesson-notes')}?{urlencode(params)}")
