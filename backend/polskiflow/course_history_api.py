"""Paginated course history using existing completion records."""
from django.conf import settings
from django.utils import timezone
from django.views.decorators.http import require_safe

from polskiflow.api_views import _error_response, _private_response, _unavailable_response, _valid_bearer, require_supabase_user
from polskiflow.content import tasks
from polskiflow.domain.course_progress import spanish_history_page
from polskiflow.learning.templatetags.ui import ui_text
from polskiflow.progress_store import load_completion_history
from polskiflow.spanish_pilot import _store_key
from polskiflow.study_mode import active_code
from polskiflow.study_review_store import load_study_rows

_RESOURCE = "course-history"
_PAGE_SIZE = 50
_PERIODS = {"7": 7, "30": 30, "90": 90, "all": None}


@require_safe
@require_supabase_user
def course_history_v1(request, course_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if course_id == "active":
        course_id = active_code(request.supabase_user)
    period = request.GET.get("period", "30")
    try:
        page = int(request.GET.get("page", "1"))
    except (TypeError, ValueError):
        page = 0
    if period not in _PERIODS or not 1 <= page <= 500:
        return _error_response("invalid_pagination", "Use page 1..500 and period 7, 30, 90, or all", 400)
    days = _PERIODS[period]

    if course_id == "pl":
        history = load_completion_history(
            request.supabase_access_token, request.supabase_user.id, page=page, page_size=_PAGE_SIZE, days=days,
        )
        if not history.available:
            return _unavailable_response(_RESOURCE)
        titles = {item["id"]: item["title"] for item in tasks()}
        entries = [_polish_entry(row, titles) for row in history.rows]
        has_next = history.has_next
    elif course_id == "es" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        key = _store_key(request)
        rows = load_study_rows(*key) if key else None
        if rows is None:
            return _unavailable_response(_RESOURCE)
        history, has_next = spanish_history_page(rows, timezone.localdate(), days=days, page=page, page_size=_PAGE_SIZE)
        entries = [
            {"activity_id": key, "completed_on": day.isoformat(), "kind": kind, "title": content.localized()["title"],
             "level": content.level, "score": None}
            for key, kind, content, day in history
        ]
    else:
        return _error_response("course_not_found", "Course was not found", 404)

    return _private_response(_RESOURCE, {
        "course_id": course_id, "period": period, "page": page, "page_size": _PAGE_SIZE,
        "has_previous": page > 1, "has_next": has_next, "completions": entries,
    })


def _polish_entry(row, titles):
    identifier = row["lesson_id"]
    title = titles.get(identifier) or identifier.replace("-", " ").replace("_", " ")
    known, total = row["cards_known"], row["cards_total"]
    score = {"known": known, "total": total} if type(known) is int and type(total) is int and total > 0 else None
    return {
        "activity_id": identifier, "title": ui_text(title), "completed_on": row["plan_date"],
        "kind": "lesson", "level": None, "score": score,
    }
