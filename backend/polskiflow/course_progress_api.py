"""Shared native progress and review queue, without migrating either schedule."""

import json
from datetime import date
from functools import partial

from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from polskiflow.api_views import (
    _error_response, _mutation_rate_limit, _private_response, _serialize_review,
    _unavailable_response, _valid_bearer, require_supabase_user,
)
from polskiflow.dictionary_store import load_personal_words
from polskiflow.domain.course_progress import spanish_progress_summary, spanish_review_catalog, spanish_review_snapshot
from polskiflow.parallel_reads import parallel_reads
from polskiflow.progress_store import load_dashboard_progress
from polskiflow.spanish_pilot import _store_key
from polskiflow.study_mode import active_code
from polskiflow.study_review_store import complete_study_review, load_study_rows

_RESOURCE = "course-progress"


@require_safe
@require_supabase_user
def course_progress_v1(request, course_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    user = request.supabase_user
    if course_id == "active":
        course_id = active_code(user)
    today = timezone.localdate()
    if course_id == "pl":
        token, owner = request.supabase_access_token, user.id
        progress, words = parallel_reads(
            partial(load_dashboard_progress, token, owner, (user.email or "learner").split("@", 1)[0]),
            partial(load_personal_words, token, owner),
        )
        if not progress.available or words is None:
            return _unavailable_response(_RESOURCE)
        summary = {"completed_lesson_count": len(progress.all_completed_lesson_ids)}
        due = [card for word in words if (card := _serialize_review(word, today))["due"]]
        due.sort(key=lambda card: (card["next_review_date"] or "9999-12-31", card["id"]))
        cards = [{
            "id": card["id"], "prompt": card["word"], "answer": card["translation"],
            "context": card["context"], "due_on": card["next_review_date"], "reviewed_at": card["last_reviewed_at"],
        } for card in due]
    elif course_id == "es" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        key = _store_key(request)
        rows = load_study_rows(*key) if key else None
        if rows is None:
            return _unavailable_response(_RESOURCE)
        summary = spanish_progress_summary(rows)
        cards = spanish_review_snapshot(rows, today)
    else:
        return _not_found()
    return _private_response(_RESOURCE, {
        "course_id": course_id, "as_of": today.isoformat(), "progress": summary,
        "due_count": len(cards), "cards": cards,
    })


@csrf_exempt
@require_POST
@require_supabase_user
def course_spanish_review_v1(request, activity_id):
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS or activity_id not in spanish_review_catalog():
        return _not_found()
    if limited := _mutation_rate_limit(request, "sm2"):
        return limited
    if request.content_type != "application/json":
        return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
    if len(request.body) > 512:
        return _error_response("payload_too_large", "Request body is too large", 413)
    try:
        payload = json.loads(request.body)
    except (ValueError, UnicodeError):
        return _error_response("invalid_json", "Request body must be valid JSON", 400)
    if (not isinstance(payload, dict) or set(payload) != {"rating", "expected_due_on", "expected_reviewed_on"}
            or payload["rating"] not in ("hard", "recalled")):
        return _invalid_rating()
    try:
        due = _day(payload["expected_due_on"])
        reviewed = _day(payload["expected_reviewed_on"]) if payload["expected_reviewed_on"] is not None else None
    except (ValueError, TypeError):
        return _invalid_rating()
    key = _store_key(request)
    rows = load_study_rows(*key) if key else None
    if rows is None:
        return _unavailable_response(_RESOURCE)
    row = rows.get(activity_id)
    if not row or not row.due_on:
        return _not_found()
    today = timezone.localdate()
    if row.due_on != due or row.last_reviewed_on != reviewed or due > today:
        return _error_response("review_stale", "Refresh the queue before grading this card again", 409)
    saved = complete_study_review(*key, activity_id, today, rating=payload["rating"])
    if not saved or saved.last_reviewed_on != today or not saved.due_on or saved.due_on <= today:
        return _unavailable_response(_RESOURCE)
    return _private_response("course-review-result", {
        "activity": {"course_id": "es", "activity_id": activity_id},
        "reviewed_on": saved.last_reviewed_on.isoformat(), "next_review_date": saved.due_on.isoformat(),
    })


def _day(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Non-canonical date")
    return parsed


def _invalid_rating():
    return _error_response("validation_error", "Use a rating and the original review dates", 400)


def _not_found():
    return _error_response("review_not_found", "Course or review card was not found", 404)
