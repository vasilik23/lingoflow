"""Bearer-authenticated Spanish study API v1 endpoints for mobile and external clients."""

from __future__ import annotations

import json

from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from polskiflow.api_views import (
    _error_response,
    _mutation_rate_limit,
    _private_response,
    _unavailable_response,
    _valid_bearer,
    require_supabase_user,
)
from polskiflow.spanish_interactive import (
    KINDS,
    interactive_storage_key,
    normalize_kind,
)
from polskiflow.audio_cdn import audio_static_url
from polskiflow.spanish_lessons import BY_ID, LESSONS
from polskiflow.study_review_store import (
    StudyRow,
    complete_study_review,
    finish_study_lesson,
    load_study_rows,
    save_study_phrase,
    unsave_study_phrase,
)

LEVELS = tuple(dict.fromkeys(lesson.level for lesson in LESSONS))


def _audio_urls(lesson_id: str) -> dict[str, str]:
    base = f"polskiflow/audio/spanish/{lesson_id}"
    return {
        "dialogue_normal": audio_static_url(f"{base}-normal.mp3"),
        "dialogue_slow": audio_static_url(f"{base}-slow.mp3"),
        "phrase_normal": audio_static_url(f"{base}-phrase-normal.mp3"),
        "phrase_slow": audio_static_url(f"{base}-phrase-slow.mp3"),
    }


def _row_state(row: StudyRow | None, today) -> dict:
    if row is None:
        return {
            "completed": False,
            "completed_on": None,
            "saved_for_review": False,
            "due_on": None,
            "review_due": False,
            "last_reviewed_on": None,
        }
    return {
        "completed": row.completed_on is not None,
        "completed_on": row.completed_on.isoformat() if row.completed_on else None,
        "saved_for_review": row.due_on is not None,
        "due_on": row.due_on.isoformat() if row.due_on else None,
        "review_due": row.due_on is not None and row.due_on <= today,
        "last_reviewed_on": row.last_reviewed_on.isoformat() if row.last_reviewed_on else None,
    }


def _interactive_items(rows: dict[str, StudyRow]) -> list[dict]:
    items = []
    for lesson in LESSONS:
        localized = lesson.localized()
        for kind, category, builder in KINDS:
            ctx = builder(lesson)
            if not ctx:
                continue
            storage_key = interactive_storage_key(lesson.id, kind)
            row = rows.get(storage_key)
            items.append(
                {
                    "lesson_id": lesson.id,
                    "kind": kind,
                    "category": category,
                    "level": lesson.level,
                    "title": localized["title"],
                    "completed": bool(row and row.completed_on is not None),
                    "completed_on": row.completed_on.isoformat() if row and row.completed_on else None,
                    "payload": ctx,
                    **({"audio_url": _audio_urls(lesson.id)["phrase_normal"], "transcript": lesson.phrase}
                       if kind == "listening_gap" else {}),
                }
            )
    return items


@require_safe
@require_supabase_user
def study_es_overview_v1(request):
    """Return Spanish A1-A2 course overview, lesson states, and interactive progress."""
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    rows = load_study_rows(request.supabase_access_token, request.supabase_user.id, "es")
    if rows is None:
        return _unavailable_response("study-es-overview")
    today = timezone.localdate()
    lessons = []
    completed_count = 0
    due_review_count = 0
    for lesson in LESSONS:
        localized = lesson.localized()
        state = _row_state(rows.get(lesson.id), today)
        if state["completed"]:
            completed_count += 1
        if state["review_due"]:
            due_review_count += 1
        lessons.append(
            {
                "id": lesson.id,
                "level": lesson.level,
                "title": localized["title"],
                "summary": localized["summary"],
                "phrase": lesson.phrase,
                "audio": _audio_urls(lesson.id),
                "state": state,
                "api_path": f"/api/v1/study/es/lessons/{lesson.id}/",
            }
        )
    interactive = _interactive_items(rows)
    interactive_completed = sum(1 for item in interactive if item["completed"])
    return _private_response(
        "study-es-overview",
        {
            "language": "es",
            "levels": list(LEVELS),
            "lesson_count": len(lessons),
            "completed_lesson_count": completed_count,
            "due_review_count": due_review_count,
            "interactive_count": len(interactive),
            "interactive_completed_count": interactive_completed,
            "lessons": lessons,
        },
    )


@require_safe
@require_supabase_user
def study_es_lesson_v1(request, lesson_id):
    """Return full content and learner state for one Spanish A1-A2 lesson."""
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    lesson = BY_ID.get(lesson_id)
    if lesson is None:
        return _error_response("study_lesson_not_found", "Spanish lesson was not found", 404)
    rows = load_study_rows(request.supabase_access_token, request.supabase_user.id, "es")
    if rows is None:
        return _unavailable_response("study-es-lesson")
    today = timezone.localdate()
    localized = lesson.localized()
    vocab = [
        {"phrase": phrase, "translation": translation}
        for phrase, translation in localized.get("vocab", ())
    ]
    return _private_response(
        "study-es-lesson",
        {
            "language": "es",
            "lesson": {
                "id": lesson.id,
                "level": lesson.level,
                "title": localized["title"],
                "summary": localized["summary"],
                "dialogue": list(lesson.dialogue_es),
                "dialogue_guide": localized["dialogue_guide"],
                "phrase": lesson.phrase,
                "grammar_note": localized.get("grammar_note", ""),
                "vocab": vocab,
                "audio": _audio_urls(lesson.id),
                "questions": [
                    {
                        "id": "start",
                        "prompt": localized["start_question"],
                        "options": list(lesson.choice_groups[0]),
                        "correct_index": int(lesson.correct_answers[0]),
                    },
                    {
                        "id": "retry",
                        "prompt": localized["retry_question"],
                        "hint": localized["retry_hint"],
                        "options": list(lesson.choice_groups[1]),
                        "correct_index": int(lesson.correct_answers[1]),
                    },
                ],
                "writing": {
                    "prompt": localized["write_prompt"],
                    "check": localized["write_check"],
                    "sample_answer": lesson.answer,
                    "checklist": list(localized.get("write_checklist", ())),
                },
                "recall": localized["recall"],
                "state": _row_state(rows.get(lesson.id), today),
            },
        },
    )


@csrf_exempt
@require_POST
@require_supabase_user
def study_es_lesson_action_v1(request, lesson_id):
    """Apply finish, save, unsave, or review action to a Spanish lesson."""
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if limited := _mutation_rate_limit(request, "result"):
        return limited
    lesson = BY_ID.get(lesson_id)
    if lesson is None:
        return _error_response("study_lesson_not_found", "Spanish lesson was not found", 404)
    if request.content_type != "application/json":
        return _error_response("unsupported_media_type", "Content-Type must be application/json", 415)
    if len(request.body) > 512:
        return _error_response("payload_too_large", "Request body is too large", 413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _error_response("invalid_json", "Request body must be valid JSON", 400)
    if not isinstance(payload, dict) or not set(payload) <= {"action", "rating"} or "action" not in payload:
        return _error_response("validation_error", "Use action (finish, save, unsave, review) and optional rating", 400)
    action = payload.get("action")
    rating = payload.get("rating")
    if action not in {"finish", "save", "unsave", "review"}:
        return _error_response("validation_error", "Unsupported Spanish lesson action", 400)
    if rating is not None and (action != "review" or rating not in {"hard", "recalled"}):
        return _error_response("validation_error", "rating must be hard or recalled for review", 400)

    today = timezone.localdate()
    token, owner = request.supabase_access_token, request.supabase_user.id
    if action == "finish":
        row = finish_study_lesson(token, owner, "es", lesson.id, today)
        if row is None or row.completed_on is None:
            return _unavailable_response("study-es-lesson-action")
        from polskiflow.learning_funnel import observe_lesson_completion

        observe_lesson_completion("es", lesson.id, acknowledged=True)
        state = _row_state(row, today)
    elif action == "save":
        row = save_study_phrase(token, owner, "es", lesson.id, today)
        if row is None:
            return _unavailable_response("study-es-lesson-action")
        state = _row_state(row, today)
    elif action == "unsave":
        ok = unsave_study_phrase(token, owner, "es", lesson.id)
        if ok is None:
            return _unavailable_response("study-es-lesson-action")
        rows = load_study_rows(token, owner, "es")
        state = _row_state(rows.get(lesson.id) if rows else None, today)
    else:
        row = complete_study_review(token, owner, "es", lesson.id, today, rating=rating)
        if row is None:
            return _unavailable_response("study-es-lesson-action")
        state = _row_state(row, today)

    return _private_response(
        "study-es-lesson-action",
        {"language": "es", "lesson_id": lesson.id, "action": action, "state": state},
    )


@require_safe
@require_supabase_user
def study_es_interactive_v1(request):
    """Return all Spanish interactive exercises with owner completion state."""
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    level = request.GET.get("level") or None
    if level is not None and level not in LEVELS:
        return _error_response("validation_error", f"level must be one of {', '.join(LEVELS)}", 400)
    rows = load_study_rows(request.supabase_access_token, request.supabase_user.id, "es")
    if rows is None:
        return _unavailable_response("study-es-interactive")
    items = _interactive_items(rows)
    if level is not None:
        items = [item for item in items if item["level"] == level]
    return _private_response(
        "study-es-interactive",
        {
            "language": "es",
            "selected_level": level,
            "exercise_count": len(items),
            "completed_count": sum(1 for item in items if item["completed"]),
            "exercises": items,
        },
    )


@csrf_exempt
@require_POST
@require_supabase_user
def study_es_interactive_complete_v1(request, lesson_id, kind):
    """Persist completion of one Spanish interactive exercise."""
    if not _valid_bearer(request):
        return _error_response("bearer_required", "A valid Bearer token is required", 401)
    if limited := _mutation_rate_limit(request, "result"):
        return limited
    lesson = BY_ID.get(lesson_id)
    normalized_kind = normalize_kind(kind)
    if lesson is None or normalized_kind is None:
        return _error_response("study_interactive_not_found", "Spanish interactive exercise was not found", 404)
    builder = next(fn for k, _cat, fn in KINDS if k == normalized_kind)
    if not builder(lesson):
        return _error_response("study_interactive_not_found", "Spanish interactive exercise was not found", 404)
    storage_key = interactive_storage_key(lesson.id, normalized_kind)
    today = timezone.localdate()
    row = finish_study_lesson(request.supabase_access_token, request.supabase_user.id, "es", storage_key, today)
    if row is None:
        return _unavailable_response("study-es-interactive-complete")
    return _private_response(
        "study-es-interactive-complete",
        {
            "language": "es",
            "lesson_id": lesson.id,
            "kind": normalized_kind,
            "completed": True,
            "completed_on": row.completed_on.isoformat() if row.completed_on else today.isoformat(),
        },
    )
