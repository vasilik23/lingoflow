"""Complete owner-scoped data export through Supabase RLS."""

import json
from dataclasses import dataclass
from functools import partial
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

from django.conf import settings

from polskiflow.parallel_reads import parallel_reads
from polskiflow.supabase_http import supabase_urlopen as urlopen


PAGE_SIZE = 500
MAX_PAGES = 100

DATASETS = {
    "profile": ("profiles", "display_name,level,daily_goal_lessons,daily_goal_minutes,practice_exclude_remote_work,streak_days,last_active_date,last_request_at,activity_tracking_started_at,created_at", "created_at.asc"),
    "lesson_completions": ("lesson_completions", "lesson_id,plan_date,cards_total,cards_known,completed_at", "plan_date.asc,lesson_id.asc"),
    "lesson_result_events": ("lesson_result_events", "event_id,lesson_id,plan_date,completed_at,cards_total,cards_known,contract_version,client_instance_id,created_at", "created_at.asc,event_id.asc"),
    "lesson_drafts": ("lesson_drafts", "lesson_id,lesson_kind,step_index,score,updated_at", "updated_at.asc,lesson_id.asc"),
    "personal_words": ("personal_words", "id,word,translation,context,source_text_id,created_at,ease_factor,interval_days,repetitions,next_review_date,last_reviewed_at", "created_at.asc,id.asc"),
    "reading_bookmarks": ("reading_bookmarks", "reading_text_id,created_at", "created_at.asc,reading_text_id.asc"),
    "lesson_bookmarks": ("lesson_bookmarks", "lesson_id,created_at", "created_at.asc,lesson_id.asc"),
    "learner_mistakes": ("learner_mistakes", "lesson_id,question_position,last_wrong_at", "last_wrong_at.asc,lesson_id.asc,question_position.asc"),
    "lesson_notes": ("lesson_notes", "lesson_id,body,updated_at", "updated_at.asc,lesson_id.asc"),
    "learning_collections": ("learning_collections", "id,name,created_at", "created_at.asc,id.asc"),
    "learning_collection_items": ("learning_collection_items", "id,collection_id,content_type,content_id,created_at", "created_at.asc,id.asc"),
    "feedback": ("user_feedback", "id,category,message,page_url,priority,status,closed_at,created_at", "created_at.asc,id.asc"),
    "reminder_preferences": ("reminder_preferences", "daily_reminder_enabled,reminder_time,timezone,updated_at", "updated_at.asc"),
    "b1_mock_attempts": ("b1_mock_attempts", "id,attempt_id,attempted_at,attempt_version,listening_correct,reading_correct,grammar_correct", "attempted_at.asc,id.asc"),
    "b1_section_attempts": ("b1_section_attempts", "id,attempt_id,attempted_at,attempt_version,section_id,correct,total", "attempted_at.asc,id.asc"),
    "b1_writing_attempts": ("b1_writing_attempts", "attempt_id,set_id,content_version,started_at,finished_at,timed_out,remaining_seconds,words_a,words_b", "finished_at.asc,attempt_id.asc"),
    "b2_listening_attempts": ("b2_listening_attempts", "attempt_id,material_id,content_version,correct,missed_mask,completed_at", "completed_at.asc,attempt_id.asc"),
    "b1_run_attempts": ("b1_run_attempts", "run_id,variant_id,content_version,started_at,finished_at,results", "finished_at.asc,run_id.asc"),
}


OPTIONAL_DATASETS = {
    "study_lesson_state": (
        "STUDY_ACCOUNT_SYNC_ENABLED",
        "study_language,lesson_id,completed_on,due_on,last_reviewed_on",
        "study_language.asc,lesson_id.asc",
    ),
    "checkpoint_completions": (
        "CHECKPOINT_ACCOUNT_SYNC_ENABLED",
        "course_id,level,unit_id,completed_on",
        "course_id.asc,level.asc,unit_id.asc",
    ),
    "user_course_preferences": (
        "STUDY_ACCOUNT_SYNC_ENABLED",
        "course_id,level,updated_at",
        "course_id.asc",
    ),
    "user_subscriptions": (
        "BILLING_ENABLED",
        "plan,status,provider,current_period_end,updated_at",
        "updated_at.asc",
    ),
}

_MISSING_TABLE = object()
_RETRYABLE_STATUS = frozenset({502, 503, 504})
_EXPORT_READ_BATCH = 4


@dataclass(frozen=True)
class PrivacyExport:
    available: bool
    datasets: dict[str, list[dict]]


def load_privacy_export(
    access_token: str | None, user_id: str, *, include_legacy_reviews: bool = False,
) -> PrivacyExport:
    """Return every supported owner row, or fail closed without a partial export."""

    if not _configured(access_token):
        return PrivacyExport(False, {})
    # Keep a bounded number of independent owner-scoped HTTP reads in flight.
    # A failed dataset still prevents issuing an incomplete snapshot.
    sources = [
        (name, partial(_load_all, table, fields, order, access_token, user_id))
        for name, (table, fields, order) in DATASETS.items()
    ]
    for table, (enabled_flag, fields, order) in OPTIONAL_DATASETS.items():
        # Write-rollout flags don't determine whether historical data exists.
        sources.append((table, partial(
            _load_all, table, fields, order, access_token, user_id,
            allow_missing=not getattr(settings, enabled_flag),
        )))
    if include_legacy_reviews:
        # Legacy web learners may have rows predating the personal-word scheduler.
        # A missing legacy table is valid; access/query failures are not.
        sources.append(("flashcard_reviews", partial(
            _load_all, "flashcard_reviews",
            "card_id,ease_factor,interval_days,repetitions,next_review_date,last_reviewed_at",
            "card_id.asc", access_token, user_id, allow_missing=True,
        )))
    exported = {}
    for start in range(0, len(sources), _EXPORT_READ_BATCH):
        chunk = sources[start:start + _EXPORT_READ_BATCH]
        results = parallel_reads(*(operation for _, operation in chunk))
        for (name, _), rows in zip(chunk, results, strict=True):
            if rows is _MISSING_TABLE:
                continue
            if rows is None:
                return PrivacyExport(False, {})
            exported[name] = rows
    return PrivacyExport(True, exported)


def _load_all(table, fields, order, access_token, user_id, *, allow_missing=False):
    rows = []
    for page in range(MAX_PAGES):
        query = urlencode({
            "select": fields,
            "user_id" if table != "profiles" else "id": f"eq.{user_id}",
            "order": order,
            "limit": str(PAGE_SIZE),
            "offset": str(len(rows)),
        })
        request = _request(f"{table}?{query}", access_token)
        for attempt in range(2):
            try:
                with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
                    batch = json.load(response)
                break
            except HTTPError as exc:
                with exc:
                    if allow_missing and page == 0 and _is_missing_table(exc, table):
                        return _MISSING_TABLE
                    if attempt or exc.code not in _RETRYABLE_STATUS:
                        return None
            except TimeoutError:
                if attempt:
                    return None
            except (URLError, ValueError):
                return None
        if not isinstance(batch, list) or not all(isinstance(item, dict) for item in batch):
            return None
        if not batch:
            return rows
        rows.extend(batch)
    return None  # Never silently truncate an unusually large export.


def _is_missing_table(exc, table):
    if exc.code != 404:
        return False
    try:
        # Keep error parsing bounded; only machine-readable PostgREST errors count.
        payload = json.loads(exc.read(8192))
    except (OSError, ValueError):
        return False
    if not isinstance(payload, dict):
        return False
    if payload.get("code") == "PGRST205":
        return True  # PostgREST: table specified in the request URI not found.
    # An undefined *dependent* relation indicates schema drift, not an optional
    # table being absent. In that case the whole export must fail.
    return payload.get("code") == "42P01" and payload.get("message") == (
        f'relation "public.{table}" does not exist'
    )


def _request(path, access_token):
    return Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/{path}",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
    )


def _configured(access_token):
    return bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and access_token)
