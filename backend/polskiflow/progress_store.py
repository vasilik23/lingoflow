"""RLS-aware persistence through the Supabase Data API."""

import hashlib
import json
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import partial
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

from django.conf import settings

from polskiflow.domain.progress import streak_with_weekly_freeze
from polskiflow.domain.lesson_results import LessonResult
from polskiflow.domain.daily_goal import minutes_from_legacy_lessons, legacy_lessons_from_minutes
from polskiflow.parallel_reads import parallel_reads
from polskiflow.supabase_http import supabase_urlopen as urlopen

_PROFILE_DASHBOARD_SELECT = "display_name,level,daily_goal_lessons,daily_goal_minutes"


class _RequestReadScope:
    """Thread-safe single-request read coalescer (never shared across requests)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[tuple, list[dict]] = {}
        self._inflight: dict[tuple, threading.Event] = {}

    def get_or_load(self, key: tuple, loader) -> list[dict] | None:
        while True:
            with self._lock:
                if key in self._entries:
                    return [dict(row) for row in self._entries[key]]
                inflight = self._inflight.get(key)
                if inflight is None:
                    event = threading.Event()
                    self._inflight[key] = event
                    break
            inflight.wait()
            with self._lock:
                if key in self._entries:
                    return [dict(row) for row in self._entries[key]]
            # Leader failed or scope was invalidated while waiting; retry directly.
            return loader()

        try:
            rows = loader()
            if rows is not None:
                snapshot = [dict(row) if isinstance(row, dict) else row for row in rows]
                with self._lock:
                    # Only store if this flight is still active (not invalidated mid-flight).
                    if self._inflight.get(key) is event:
                        self._entries[key] = snapshot
            return rows
        finally:
            with self._lock:
                if self._inflight.get(key) is event:
                    self._inflight.pop(key, None)
            event.set()

    def peek(self, key: tuple) -> list[dict] | None:
        with self._lock:
            rows = self._entries.get(key)
            return [dict(row) for row in rows] if rows is not None else None

    def invalidate(self) -> None:
        with self._lock:
            self._entries.clear()
            events = list(self._inflight.values())
            self._inflight.clear()
        for event in events:
            event.set()


_REQUEST_READ_SCOPE: ContextVar[_RequestReadScope | None] = ContextVar(
    "polskiflow_progress_read_scope", default=None
)


@contextmanager
def request_read_scope():
    """Activate request-local read coalescing for the duration of one HTTP request."""
    token = _REQUEST_READ_SCOPE.set(_RequestReadScope())
    try:
        yield
    finally:
        _REQUEST_READ_SCOPE.reset(token)


def invalidate_request_read_scope() -> None:
    scope = _REQUEST_READ_SCOPE.get()
    if scope is not None:
        scope.invalidate()


def _scope_key(table: str, query: dict[str, str], access_token: str) -> tuple:
    token_digest = hashlib.sha256(access_token.encode("utf-8")).hexdigest()
    return (
        settings.SUPABASE_URL.rstrip("/"),
        token_digest,
        table,
        tuple(sorted(query.items())),
    )


@dataclass(frozen=True)
class DashboardProgress:
    display_name: str
    level: str
    streak_days: int
    completed_lesson_ids: frozenset[str]
    available: bool
    all_completed_lesson_ids: frozenset[str] = frozenset()
    active_days: int = 0
    weekly_active_days: int = 0
    weekly_completed_count: int = 0
    previous_week_active_days: int = 0
    previous_week_completed_count: int = 0
    monthly_active_days: int = 0
    monthly_completed_count: int = 0
    daily_goal_lessons: int = 4
    recent_daily_completion_counts: tuple[int, ...] = ()
    recent_completion_results: tuple[dict, ...] = ()
    daily_goal_minutes: int = 15
    streak_freeze_used: bool = False

    @property
    def completed_count(self) -> int:
        return len(self.completed_lesson_ids)

    @property
    def weekly_active_days_delta(self) -> int:
        return self.weekly_active_days - self.previous_week_active_days

    @property
    def weekly_completed_delta(self) -> int:
        return self.weekly_completed_count - self.previous_week_completed_count


@dataclass(frozen=True)
class CompletionSaveResult:
    saved: bool
    retryable: bool


@dataclass(frozen=True)
class CompletionHistoryPage:
    rows: tuple[dict, ...]
    available: bool
    has_previous: bool
    has_next: bool
    page: int


@dataclass(frozen=True)
class LessonCompletionLookup:
    available: bool
    row: dict | None = None


def load_latest_lesson_completion(access_token, user_id, lesson_id) -> LessonCompletionLookup:
    """Only read the newest completion of this lesson for the verified owner."""
    if not _configured(access_token):
        return LessonCompletionLookup(False)
    rows = _get_rows("lesson_completions", {
        "select": "lesson_id,plan_date,cards_total,cards_known",
        "user_id": f"eq.{user_id}", "lesson_id": f"eq.{lesson_id}",
        "order": "plan_date.desc", "limit": "1",
    }, access_token)
    if rows is None or (rows and (not isinstance(rows[0], dict) or rows[0].get("lesson_id") != lesson_id)):
        return LessonCompletionLookup(False)
    return LessonCompletionLookup(True, rows[0] if rows else None)


def load_profile_level(access_token: str | None, user_id: str) -> str | None:
    """Read only the caller's saved course level for standalone practice."""
    if not _configured(access_token):
        return None
    scope = _REQUEST_READ_SCOPE.get()
    if scope is not None:
        dashboard_profile_key = _scope_key(
            "profiles",
            {"select": _PROFILE_DASHBOARD_SELECT, "id": f"eq.{user_id}", "limit": "1"},
            access_token,
        )
        cached_rows = scope.peek(dashboard_profile_key)
        if cached_rows is not None:
            level = cached_rows[0].get("level") if cached_rows and isinstance(cached_rows[0], dict) else None
            return level if isinstance(level, str) else None
    rows = _get_rows(
        "profiles", {"select": "level", "id": f"eq.{user_id}", "limit": "1"}, access_token
    )
    level = rows[0].get("level") if rows and isinstance(rows[0], dict) else None
    return level if isinstance(level, str) else None


def load_dashboard_progress(
    access_token: str | None,
    user_id: str,
    fallback_name: str,
) -> DashboardProgress:
    """Read the signed-in learner's profile and completion history via RLS."""

    if not _configured(access_token):
        return _empty_dashboard(fallback_name)

    profile, completions = parallel_reads(
        partial(
            _get_rows,
            "profiles",
            {"select": _PROFILE_DASHBOARD_SELECT, "id": f"eq.{user_id}", "limit": "1"},
            access_token,
        ),
        partial(
            _get_rows,
            "lesson_completions",
            {
                "select": "lesson_id,plan_date,cards_total,cards_known",
                "user_id": f"eq.{user_id}",
                "order": "plan_date.desc",
                "limit": "1500",
            },
            access_token,
        ),
    )
    return build_dashboard_progress(
        profile,
        completions,
        fallback_name,
        available=profile is not None and completions is not None,
    )


def build_dashboard_progress(
    profile: list[dict] | None,
    completions: list[dict] | None,
    fallback_name: str,
    *,
    available: bool,
) -> DashboardProgress:
    profile_row = profile[0] if profile else {}
    completion_rows = completions or []
    today = _utc_today()
    active_dates = []
    weekly_dates = set()
    weekly_lesson_ids = set()
    previous_week_dates = set()
    previous_week_lesson_ids = set()
    monthly_dates = set()
    monthly_lesson_ids = set()
    completed_today = set()
    completed_all_time = set()
    recent_completion_results = []
    recent_lessons_by_date = {
        today - timedelta(days=offset): set() for offset in range(28)
    }
    for completion in completion_rows:
        try:
            plan_date = datetime.strptime(completion["plan_date"], "%Y-%m-%d").date()
        except (KeyError, TypeError, ValueError):
            continue
        active_dates.append(plan_date)
        lesson_id = completion.get("lesson_id")
        if lesson_id and plan_date in recent_lessons_by_date:
            recent_lessons_by_date[plan_date].add(lesson_id)
        if today - timedelta(days=29) <= plan_date <= today:
            monthly_dates.add(plan_date)
            if lesson_id:
                monthly_lesson_ids.add(lesson_id)
        if today - timedelta(days=6) <= plan_date <= today:
            weekly_dates.add(plan_date)
            if lesson_id:
                weekly_lesson_ids.add(lesson_id)
        elif today - timedelta(days=13) <= plan_date <= today - timedelta(days=7):
            previous_week_dates.add(plan_date)
            if lesson_id:
                previous_week_lesson_ids.add(lesson_id)
        if lesson_id:
            completed_all_time.add(lesson_id)
            if plan_date == today:
                completed_today.add(lesson_id)
            if today - timedelta(days=29) <= plan_date <= today:
                cards_total = completion.get("cards_total")
                cards_known = completion.get("cards_known")
                if (
                    isinstance(cards_total, int)
                    and not isinstance(cards_total, bool)
                    and cards_total > 0
                    and isinstance(cards_known, int)
                    and not isinstance(cards_known, bool)
                    and 0 <= cards_known <= cards_total
                ):
                    recent_completion_results.append(
                        {
                            "lesson_id": lesson_id,
                            "plan_date": plan_date.isoformat(),
                            "cards_total": cards_total,
                            "cards_known": cards_known,
                        }
                    )

    streak_days, streak_freeze_used = streak_with_weekly_freeze(active_dates, today)
    return DashboardProgress(
        display_name=profile_row.get("display_name") or fallback_name,
        level=profile_row.get("level") or "A1",
        streak_days=streak_days,
        streak_freeze_used=streak_freeze_used,
        completed_lesson_ids=frozenset(completed_today),
        available=available,
        all_completed_lesson_ids=frozenset(completed_all_time),
        active_days=len(set(active_dates)),
        weekly_active_days=len(weekly_dates),
        weekly_completed_count=len(weekly_lesson_ids),
        previous_week_active_days=len(previous_week_dates),
        previous_week_completed_count=len(previous_week_lesson_ids),
        monthly_active_days=len(monthly_dates),
        monthly_completed_count=len(monthly_lesson_ids),
        daily_goal_lessons=profile_row.get("daily_goal_lessons") or 4,
        daily_goal_minutes=profile_row.get("daily_goal_minutes") or minutes_from_legacy_lessons(profile_row.get("daily_goal_lessons") or 4),
        recent_daily_completion_counts=tuple(
            len(recent_lessons_by_date[today - timedelta(days=offset)])
            for offset in range(27, -1, -1)
        ),
        recent_completion_results=tuple(recent_completion_results),
    )


def save_lesson_completion(
    access_token: str | None,
    user_id: str,
    lesson_id: str,
    cards_total: int,
    cards_known: int,
) -> bool:
    """Upsert today's completion as the authenticated user.

    Local development without Supabase remains usable; in a configured
    environment, a rejected or unavailable write is reported to the UI.
    """

    return save_lesson_completion_result(
        access_token, user_id, lesson_id, cards_total, cards_known
    ).saved


def load_completion_history(
    access_token: str | None,
    user_id: str,
    *,
    page: int = 1,
    page_size: int = 20,
    days: int | None = None,
) -> CompletionHistoryPage:
    """Load one owner-scoped page of lesson completion details through RLS."""

    page = max(1, min(page, 500))
    query = {
        "select": "lesson_id,plan_date,cards_total,cards_known",
        "user_id": f"eq.{user_id}",
        "order": "plan_date.desc,lesson_id.asc",
        "limit": str(page_size + 1),
        "offset": str((page - 1) * page_size),
    }
    if days is not None:
        query["plan_date"] = f"gte.{(_utc_today() - timedelta(days=days - 1)).isoformat()}"
    if not _configured(access_token):
        return CompletionHistoryPage((), False, page > 1, False, page)
    rows = _get_rows("lesson_completions", query, access_token)
    if rows is None:
        return CompletionHistoryPage((), False, page > 1, False, page)
    return CompletionHistoryPage(
        tuple(rows[:page_size]), True, page > 1, len(rows) > page_size, page
    )


def save_lesson_completion_result(
    access_token: str | None,
    user_id: str,
    lesson_id: str,
    cards_total: int,
    cards_known: int,
) -> CompletionSaveResult:
    """Save a completion and identify failures that are safe to retry later."""

    if not _configured(access_token):
        return CompletionSaveResult(saved=False, retryable=False)
    query = urlencode({"on_conflict": "user_id,lesson_id,plan_date"})
    payload = {
        "user_id": user_id,
        "lesson_id": lesson_id,
        "plan_date": _utc_today().isoformat(),
        "cards_total": cards_total,
        "cards_known": cards_known,
    }
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/lesson_completions?{query}",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
    )
    try:
        with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            saved = response.status in (200, 201, 204)
            if saved:
                invalidate_request_read_scope()
            return CompletionSaveResult(saved=saved, retryable=response.status >= 500)
    except HTTPError as error:
        return CompletionSaveResult(saved=False, retryable=error.code >= 500)
    except (URLError, TimeoutError):
        return CompletionSaveResult(saved=False, retryable=True)


def record_lesson_result_event(
    access_token: str | None, result: LessonResult
) -> dict | None:
    """Atomically record an immutable event and update its completion projection."""
    if not _configured(access_token):
        return None
    payload = {
        "p_event_id": result.event_id,
        "p_lesson_id": result.lesson_id,
        "p_plan_date": result.plan_date,
        "p_completed_at": result.completed_at,
        "p_cards_total": result.cards_total,
        "p_cards_known": result.cards_known,
        "p_contract_version": result.contract_version,
        "p_client_instance_id": result.client_instance_id,
        "p_payload_hash": result.payload_hash,
    }
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/rpc/record_lesson_result",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            stored = json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None
    if isinstance(stored, dict):
        invalidate_request_read_scope()
        return stored
    return None


def load_profile_display_name(access_token: str | None, user_id: str) -> str | None:
    """Return only the name from the authenticated learner's existing profile."""
    if not _configured(access_token):
        return None
    rows = _get_rows(
        "profiles", {"select": "display_name", "id": f"eq.{user_id}", "limit": "1"}, access_token
    )
    name = rows[0].get("display_name") if rows and isinstance(rows[0], dict) else None
    return name if isinstance(name, str) else None


def save_profile_display_name(access_token: str | None, user_id: str, display_name: str) -> bool:
    """Write just the existing owner profile's name, verifying the affected row."""
    if not _configured(access_token) or not display_name.strip() or len(display_name) > 80:
        return False
    query = urlencode({"id": f"eq.{user_id}", "select": "display_name"})
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/profiles?{query}",
        data=json.dumps({"display_name": display_name}).encode(),
        method="PATCH",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        },
    )
    try:
        with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            saved = response.status == 200 and json.load(response) == [{"display_name": display_name}]
    except (HTTPError, URLError, TimeoutError, ValueError):
        return False
    if saved:
        invalidate_request_read_scope()
    return saved


def save_profile_settings(
    access_token: str | None,
    user_id: str,
    display_name: str | None,
    level: str,
    daily_goal_lessons: int = 4,
    *,
    daily_goal_minutes: int | None = None,
) -> bool:
    """Update the authenticated learner's existing profile through RLS."""

    if not _configured(access_token):
        return False
    request = Request(
        f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/profiles?"
        f"{urlencode({'id': f'eq.{user_id}'})}",
        data=json.dumps({**({"display_name": display_name} if display_name is not None else {}), "level": level,
            "daily_goal_lessons": legacy_lessons_from_minutes(daily_goal_minutes) if daily_goal_minutes is not None else daily_goal_lessons,
            "daily_goal_minutes": daily_goal_minutes if daily_goal_minutes is not None else minutes_from_legacy_lessons(daily_goal_lessons)}).encode(),
        method="PATCH",
        headers={
            "apikey": settings.SUPABASE_ANON_KEY,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        },
    )
    try:
        with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
            saved = response.status in (200, 204)
            if saved:
                invalidate_request_read_scope()
            return saved
    except (HTTPError, URLError, TimeoutError):
        return False


def _get_rows(table: str, query: dict[str, str], access_token: str) -> list[dict] | None:
    def _fetch() -> list[dict] | None:
        request = Request(
            f"{settings.SUPABASE_URL.rstrip('/')}/rest/v1/{table}?{urlencode(query)}",
            headers={
                "apikey": settings.SUPABASE_ANON_KEY,
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=settings.SUPABASE_AUTH_TIMEOUT) as response:
                rows = json.load(response)
                return rows if isinstance(rows, list) else None
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
            return None

    scope = _REQUEST_READ_SCOPE.get()
    if scope is None:
        return _fetch()
    return scope.get_or_load(_scope_key(table, query, access_token), _fetch)


def _configured(access_token: str | None) -> bool:
    return bool(settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and access_token)


def _empty_dashboard(fallback_name: str) -> DashboardProgress:
    return DashboardProgress(fallback_name, "A1", 0, frozenset(), False)


def _utc_today():
    return datetime.now(timezone.utc).date()
