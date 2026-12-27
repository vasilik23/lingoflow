"""Owner-scoped learning history UI."""

from functools import partial

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from polskiflow.auth_views import require_browser_user
from polskiflow.content import tasks
from polskiflow.dictionary_store import load_personal_words
from polskiflow.domain.progress_overview import build_progress_overview
from polskiflow.domain.learning_insights import build_learning_insights
from polskiflow.domain.weekly_review import build_weekly_review
from polskiflow.parallel_reads import parallel_reads
from polskiflow.progress_store import load_completion_history, load_dashboard_progress
from polskiflow.b1_run_store import load_b1_run_attempts
from polskiflow.b1_writing_store import load_writing_attempts
from polskiflow.b2_listening_store import load_listening_results


PERIODS = {"7": 7, "30": 30, "90": 90, "all": None}


@require_browser_user
@require_GET
def learning_history(request: HttpRequest) -> HttpResponse:
    period = request.GET.get("period", "30")
    if period not in PERIODS:
        period = "30"
    try:
        page_number = int(request.GET.get("page", "1"))
    except (TypeError, ValueError):
        page_number = 1
    from polskiflow.study_mode import active_web_code

    if active_web_code(request) == "es":
        return _spanish_history(request, period, max(1, min(500, page_number)))
    view = request.GET.get("view", "")
    open_panel = view if view in {"journal", "exam"} else ""
    if not open_panel and ("period" in request.GET or "page" in request.GET):
        open_panel = "journal"
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    days = PERIODS[period]
    page, dashboard, personal_words, b2_listening, b1_writings, b1_runs = parallel_reads(
        partial(load_completion_history, token, owner, page=max(1, page_number), days=days),
        partial(load_dashboard_progress, token, owner, fallback_name),
        partial(load_personal_words, token, owner),
        partial(load_listening_results, token, owner),
        partial(load_writing_attempts, token, owner, days=days),
        partial(load_b1_run_attempts, token, owner, days=days),
    )
    lesson_tasks = tasks()
    lesson_map = {lesson["id"]: lesson for lesson in lesson_tasks}
    rows = []
    for completion in page.rows:
        lesson = lesson_map.get(completion.get("lesson_id"), {})
        if completion.get("lesson_id") == "dictionary-practice":
            lesson = {"title": "Повторение словаря", "emoji": "🔁"}
            href = reverse("dictionary-practice")
        elif lesson.get("id"):
            href = reverse("lesson", args=[lesson["id"]])
        else:
            href = ""
        total = completion.get("cards_total") or 0
        known = completion.get("cards_known") or 0
        rows.append({
            **completion,
            "href": href,
            "title": lesson.get("title") or completion.get("lesson_id") or "Урок",
            "emoji": lesson.get("emoji") or "✓",
            "level": lesson.get("level") or "—",
            "source": "Самооценка карточек" if lesson.get("kind") in {"words", "review"} or completion.get("lesson_id") == "dictionary-practice" else "Проверяемые ответы" if lesson.get("kind") in {"grammar", "quiz", "reading-check"} else "",
            "score": f"{known} / {total}" if total else "завершён",
        })
    utc_today = timezone.now().date()
    response = render(request, "history.html", {
        **build_progress_overview(dashboard, lesson_tasks, personal_words),
        "history_rows": rows,
        "history_available": page.available,
        "history_page": page,
        "selected_period": period,
        "history_open_panel": open_panel,
        "insights": build_learning_insights(dashboard, lesson_tasks, today=utc_today),
        "weekly_review": build_weekly_review(dashboard, lesson_tasks, today=utc_today),
        "b2_listening_results": b2_listening,
        "b1_writings": b1_writings,
        "b1_runs": b1_runs,
    })

    response["Cache-Control"] = "private, no-store"
    return response


def _spanish_history(request, period, page):
    from polskiflow.domain.course_progress import spanish_history_page
    from polskiflow.spanish_interactive import _exercise_url
    from polskiflow.spanish_lessons import LESSONS
    from polskiflow.spanish_level import spanish_level_preference
    from polskiflow.spanish_pilot import _remote_rows, _store_key

    rows = _remote_rows(request, _store_key(request))
    selected_level = spanish_level_preference(request) or "A1"
    level_lessons = [lesson for lesson in LESSONS if lesson.level == selected_level]
    course_total = len(LESSONS)
    level_total = len(level_lessons)
    course_completed = 0
    level_completed = 0
    weekly_completed = 0
    weekly_active_days = 0
    monthly = None
    entries = []
    has_next = False
    if rows is not None:
        today = timezone.localdate()
        course_completed = sum(1 for lesson in LESSONS if lesson.id in rows and rows[lesson.id].completed_on)
        level_completed = sum(1 for lesson in level_lessons if lesson.id in rows and rows[lesson.id].completed_on)
        week_entries, _ = spanish_history_page(rows, today, days=7, page=1, page_size=500)
        weekly_completed = len(week_entries)
        weekly_active_days = len({day for _, _, _, day in week_entries})
        from django.utils.translation import get_language
        from polskiflow.package_activity_streak import monthly_activity_insights
        all_entries, _ = spanish_history_page(rows, today, days=30, page=1, page_size=500)
        monthly = monthly_activity_insights(
            ((day, kind) for _, kind, _, day in all_entries),
            today,
            locale=(get_language() or "ru").split("-", 1)[0].lower(),
        )
        completions, has_next = spanish_history_page(rows, today, days=PERIODS[period],
                                                     page=page, page_size=50)
        for _, kind, material, day in completions:
            if kind == "lesson":
                url = reverse(material.route)
            elif kind == "reading":
                url = reverse("spanish-reading-detail", args=(material.id,))
            else:
                url = _exercise_url(material.id, kind=kind)
            entries.append({"title": material.localized()["title"], "level": material.level, "kind": kind,
                            "completed_on": day, "url": url})
    level_percent = round(level_completed * 100 / level_total) if level_total else 0
    course_percent = round(course_completed * 100 / course_total) if course_total else 0
    response = render(request, "spanish_history.html", {
        "entries": entries, "available": rows is not None, "page": page, "period": period,
        "has_next": has_next, "has_previous": page > 1 and rows is not None,
        "selected_level": selected_level,
        "level_completed": level_completed, "level_total": level_total, "level_percent": level_percent,
        "course_completed": course_completed, "course_total": course_total, "course_percent": course_percent,
        "weekly_completed": weekly_completed, "weekly_active_days": weekly_active_days,
        "monthly": monthly,
    })
    response["Cache-Control"] = "private, no-store"
    return response
