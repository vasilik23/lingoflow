"""Authenticated Spanish missions, plus an account-free first-step café demo."""

import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.core import signing
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.formats import date_format
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.public_trial_next import trial_next
from polskiflow.spanish_lessons import (
    BY_ID, CAFE, LESSONS, answer_feedback, interface_language, progress_summary, ui_copy,
)
from polskiflow.domain.choice_answers import grade_choice
from polskiflow.domain.today_activity import first_pending as _first_pending, mission_candidates
from polskiflow.domain.lesson_continuation import next_mission_after
from polskiflow.spanish_listening_gap import listening_gap_context
from polskiflow.spanish_phrase_builder import phrase_builder_context
from polskiflow.spanish_roleplay import roleplay_context
from polskiflow.study_mode import active_code, learn_level_url

COOKIE_NAME = "lingoflow_es_cafe_review"
COOKIE_PATH = "/pilot/es/a1/cafe/"
COOKIE_SALT = "lingoflow.es.cafe.review.v1"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30
PROGRESS_COOKIE = "lingoflow_es_study"
PROGRESS_SALT = "lingoflow.es.study.v1"
VOCAB_COOKIE = "lingoflow_es_vocab"
VOCAB_SALT = "lingoflow.es.vocab.v1"
STEPS = frozenset({"start", "retry", "retry-again", "write", "done", "review"})
RESUME_STEPS = frozenset({"retry", "retry-again", "write"})


@dataclass(frozen=True)
class LocalStudy:
    phase: str = "start"
    completed_on: date | None = None
    due_on: date | None = None
    passed_question: str = ""
    last_reviewed_on: date | None = None


@dataclass(frozen=True)
class LocalVocab:
    due_on: date | None = None
    last_reviewed_on: date | None = None


def vocab_storage_key(lesson_id, index):
    return f"vocab-{lesson_id}-{index}"


def _vocab_cookie_name(owner_key):
    return f"{VOCAB_COOKIE}_{owner_key[:24]}"


def _valid_vocab_keys():
    from polskiflow.spanish_reading_vocab import reading_vocab_keys

    return reading_vocab_keys() | {
        vocab_storage_key(lesson.id, idx)
        for lesson in LESSONS
        for idx in range(len(lesson.vocab.get("ru", ())))
    }


def _vocab_entry(lesson, index):
    items = lesson.localized().get("vocab", ())
    if not isinstance(index, int) or index < 0 or index >= len(items):
        return None
    return items[index]


def _read_vocab_local(request, owner_key):
    name = _vocab_cookie_name(owner_key)
    raw = request.COOKIES.get(name, "")
    if not raw:
        return {}
    try:
        payload = signing.loads(raw, salt=VOCAB_SALT, max_age=COOKIE_MAX_AGE)
    except signing.BadSignature:
        legacy = request.get_signed_cookie(name, default="", salt=VOCAB_SALT, max_age=COOKIE_MAX_AGE)
        try:
            payload = json.loads(legacy)
        except (ValueError, TypeError):
            return {}
    if not isinstance(payload, dict):
        return {}
    owner = payload.get("owner")
    if not isinstance(owner, str) or not constant_time_compare(owner, owner_key):
        return {}
    items = payload.get("items")
    if not isinstance(items, dict):
        return {}
    valid = _valid_vocab_keys()
    known = {}
    for key, values in items.items():
        if key not in valid or not isinstance(values, list) or not (1 <= len(values) <= 2):
            continue
        due = _parse_day(values[0])
        reviewed = _parse_day(values[1]) if len(values) == 2 else None
        if due is None:
            continue
        if reviewed is not None and reviewed >= due:
            reviewed = None
        known[key] = LocalVocab(due, reviewed)
    return known


def _write_vocab_local(response, owner_key, rows):
    items = {}
    for key, row in sorted(rows.items()):
        if row.due_on is None:
            continue
        items[key] = (
            [row.due_on.isoformat(), row.last_reviewed_on.isoformat()]
            if row.last_reviewed_on else [row.due_on.isoformat()]
        )
    payload = {"owner": owner_key, "items": items}
    response.set_cookie(
        _vocab_cookie_name(owner_key),
        signing.dumps(payload, salt=VOCAB_SALT, compress=True),
        max_age=COOKIE_MAX_AGE,
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    return response


def _vocab_effective_state(vkey, vocab_local, remote):
    if remote is not None and vkey in remote:
        account = remote[vkey]
        return account.due_on, account.last_reviewed_on, bool(account.due_on)
    browser = vocab_local.get(vkey, LocalVocab())
    return browser.due_on, browser.last_reviewed_on, False


def _owner_key(request):
    return salted_hmac(
        "lingoflow.es.cafe.owner.v1",
        str(request.supabase_user.id),
        algorithm="sha256",
    ).hexdigest()


def _cookie_name(owner_key):
    return f"{COOKIE_NAME}_{owner_key[:24]}"


def _progress_cookie(owner_key):
    return f"{PROGRESS_COOKIE}_{owner_key[:24]}"


def _parse_day(value):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _read_legacy(request, owner_key):
    raw = request.get_signed_cookie(
        _cookie_name(owner_key), default="", salt=COOKIE_SALT, max_age=COOKIE_MAX_AGE
    )
    key, _, value = raw.partition(":")
    return _parse_day(value) if constant_time_compare(key, owner_key) else None


def _read_local(request, owner_key):
    raw = request.get_signed_cookie(
        _progress_cookie(owner_key), default="", salt=PROGRESS_SALT, max_age=COOKIE_MAX_AGE
    )
    try:
        payload = json.loads(raw)
    except (ValueError, TypeError):
        payload = {}
    if not isinstance(payload, dict) or payload.get("owner") != owner_key:
        payload = {}

    known = {}
    for lesson in LESSONS:
        values = payload.get(lesson.id)
        if not isinstance(values, dict):
            continue
        phase = values.get("phase")
        passed = values.get("passed")
        known[lesson.id] = LocalStudy(
            phase if isinstance(phase, str) and phase in STEPS else "start",
            _parse_day(values.get("completed")),
            _parse_day(values.get("due")),
            passed if phase == "write" and passed in ("start", "retry") else "",
            _parse_day(values.get("reviewed")),
        )

    legacy = _read_legacy(request, owner_key)
    if legacy and not known.get("cafe", LocalStudy()).due_on:
        older = known.get("cafe", LocalStudy())
        known["cafe"] = LocalStudy(older.phase, older.completed_on, legacy, older.passed_question, older.last_reviewed_on)
    return known


def _write_local(response, owner_key, rows):
    payload = {"owner": owner_key}
    for lesson_id, row in rows.items():
        payload[lesson_id] = {
            "phase": row.phase,
            "completed": row.completed_on.isoformat() if row.completed_on else None,
            "due": row.due_on.isoformat() if row.due_on else None,
        }
        if row.passed_question:
            payload[lesson_id]["passed"] = row.passed_question
        if row.last_reviewed_on:
            payload[lesson_id]["reviewed"] = row.last_reviewed_on.isoformat()
    response.set_signed_cookie(
        _progress_cookie(owner_key),
        json.dumps(payload, separators=(",", ":")),
        salt=PROGRESS_SALT,
        max_age=COOKIE_MAX_AGE,
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    return response


def _next_review_days(rating, due, last_reviewed_on):
    if rating != "recalled":
        return 1
    # Match the SQL RPC. Use the scheduled interval, not how late the
    # learner arrived. Legacy rows with no review history start at 3 days.
    previous = (due - last_reviewed_on).days if last_reviewed_on else 1
    return 3 if previous < 3 else 7 if previous < 7 else 14


def _store_key(request):
    if not (
        settings.STUDY_ACCOUNT_SYNC_ENABLED and request.supabase_access_token
        and settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY
    ):
        return None
    return (request.supabase_access_token, request.supabase_user.id, "es")


def _remote_rows(request, key):
    from polskiflow.study_review_store import load_study_rows

    if not key:
        return None
    if not hasattr(request, "_es_study_rows"):
        request._es_study_rows = load_study_rows(*key)
    return request._es_study_rows


def _url(lesson, phase="start"):
    url = reverse(lesson.route)
    return url if phase == "start" else f"{url}?{urlencode({'phase': phase})}"


def _go(lesson, phase="start"):
    return redirect(_url(lesson, phase))


def _resume_phase(browser, completed):
    return browser.phase if browser.phase in RESUME_STEPS and not completed else "start"


def spanish_study_state(request, *, include_synced_checkpoints=False):
    """One view-model for Today, Learn and Practice without writing to storage."""
    owner_key = _owner_key(request)
    local = _read_local(request, owner_key)
    key = _store_key(request)
    account_rows = _remote_rows(request, key)
    remote = account_rows or {}
    today = timezone.localdate()
    lessons = []
    by_level = {}
    for lesson in LESSONS:
        labels = lesson.localized()
        browser = local.get(lesson.id, LocalStudy())
        account = remote.get(lesson.id)
        due = (account.due_on if account else None) or browser.due_on
        completed_on = (account.completed_on if account else None) or browser.completed_on
        completed = bool(completed_on or due)
        resume = _resume_phase(browser, completed)
        item = {
            "id": lesson.id,
            "level": lesson.level,
            "title": labels["title"],
            "summary": labels["summary"],
            "url": _url(lesson),
            "continue_url": _url(lesson, resume),
            "review_url": _url(lesson, "review"),
            "phrase": lesson.phrase,
            "completed": completed,
            "completed_on": completed_on,
            "progress_started": bool(resume != "start" or completed),
            "due": due,
            "review_ready": due is not None and due <= today,
        }
        lessons.append(item)
        by_level.setdefault(lesson.level, []).append(item)
    from polskiflow.spanish_level import spanish_level_preference
    preferred_level = spanish_level_preference(request)
    candidates = mission_candidates(lessons, preferred_level)
    next_lesson = _first_pending(candidates)
    completed_count = sum(1 for lesson in lessons if lesson["completed"])
    total_lessons = len(lessons)
    vocab_local = _read_vocab_local(request, owner_key)
    vocab_due = []
    vocab_upcoming = []
    for lesson in LESSONS:
        lesson_labels = lesson.localized()
        for index, (phrase_es, meaning) in enumerate(lesson_labels["vocab"]):
            vkey = vocab_storage_key(lesson.id, index)
            v_due, _, _ = _vocab_effective_state(vkey, vocab_local, account_rows)
            if v_due is None:
                continue
            ready = v_due <= today
            v_item = {
                "id": vkey,
                "lesson_id": lesson.id,
                "vocab_index": index,
                "is_vocab": True,
                "level": lesson.level,
                "title": phrase_es,
                "meaning": meaning,
                "lesson_title": lesson_labels["title"],
                "phrase": phrase_es,
                "review_url": reverse("spanish-vocab-review", kwargs={"lesson_id": lesson.id, "index": index}),
                "due": v_due,
                "review_ready": ready,
            }
            if ready:
                vocab_due.append(v_item)
            else:
                vocab_upcoming.append(v_item)
    from polskiflow.spanish_interactive import completed_interactive_keys, delayed_roleplay, next_interactive_recommendation
    from polskiflow.spanish_lessons import interface_language
    from polskiflow.spanish_reading import READINGS, completed_reading_ids
    from polskiflow.spanish_reading_vocab import COPY as READING_VOCAB_COPY, reading_review_items
    from polskiflow.spanish_mistakes import load_spanish_mistakes, mistake_copy
    from polskiflow.practice_drills import drill_copy
    from polskiflow.adaptive_plan import build_spanish_adaptive_recommendation
    from polskiflow.unit_checkpoints import checkpoint_links, course_units

    reading_items, mastered_words = reading_review_items(vocab_local, account_rows, today)
    vocab_due.extend(item for item in reading_items if item["review_ready"])
    vocab_upcoming.extend(item for item in reading_items if not item["review_ready"])
    interactive_done = completed_interactive_keys(request, account_rows)
    next_interactive = next_interactive_recommendation(interactive_done, level=preferred_level)
    due_all = sorted(
        [*(lesson for lesson in lessons if lesson["review_ready"]), *vocab_due],
        key=lambda item: item["due"],
    )
    upcoming_all = sorted(
        [*(lesson for lesson in lessons if lesson["due"] and not lesson["review_ready"]), *vocab_upcoming],
        key=lambda item: item["due"],
    )
    unavailable = bool(key and account_rows is None)
    read_done = set() if unavailable else completed_reading_ids(request, account_rows)
    target_level = preferred_level or (next_lesson["level"] if next_lesson else "")
    unread_candidates = [
        item for item in READINGS
        if item.id not in read_done and (not target_level or item.level == target_level)
    ] or [item for item in READINGS if item.id not in read_done]
    lang_code = interface_language()
    unread_reading = None
    if unread_candidates:
        pick = unread_candidates[0]
        reading_url = reverse("spanish-reading-detail", args=[pick.id])
        if target_level:
            reading_url = f"{reading_url}?level={target_level}"
        unread_reading = {
            "id": pick.id,
            "level": pick.level,
            "title": pick.titles.get(lang_code, pick.title_es),
            "title_es": pick.title_es,
            "url": reading_url,
        }
    adaptive_recommendation = build_spanish_adaptive_recommendation(
        unavailable=unavailable,
        due_lessons=due_all,
        next_lesson=next_lesson,
        next_interactive=next_interactive,
        completed_lesson_count=completed_count,
        unread_reading=unread_reading,
        locale=lang_code,
    )
    practical_repeat = None
    if not unavailable:
        practical_repeat = delayed_roleplay(
            lessons, interactive_done, today=today, level=preferred_level,
            exclude=((next_interactive or {}).get("url"),) if not next_lesson and not due_all else (),
        )
    unit_sections = {}
    for level, rows in by_level.items():
        units = course_units("es", level)
        links = checkpoint_links(request, "es", level, units, include_synced=include_synced_checkpoints)
        by_id = {row["id"]: row for row in rows}
        unit_sections[level] = [
            {**link, "lessons": [by_id[lesson_id] for lesson_id in unit.members if lesson_id in by_id]}
            for unit, link in zip(units, links, strict=True)
        ]
    from polskiflow.audio_cdn import audio_static_url
    from polskiflow.pwa_version import PWA_SHELL_VERSION

    next_ids = [item["id"] for item in candidates if item != next_lesson]
    audio_ids = [next_lesson["id"], *next_ids[:1]] if next_lesson else []
    audio_prefetch = [
        audio_static_url(f"polskiflow/audio/spanish/{lesson_id}{suffix}-normal.mp3",
                         query=f"shell={PWA_SHELL_VERSION}")
        for lesson_id in audio_ids for suffix in ("", "-phrase")
    ]
    from polskiflow.domain.course_progress import spanish_streak
    from polskiflow.spanish_interactive import _read_interactive_local
    from polskiflow.spanish_reading import _read_local as read_local_reading

    return {
        "audio_prefetch": audio_prefetch,
        **spanish_streak(
            remote, today, browser_lessons=local, browser_vocabulary=vocab_local,
            browser_completions=(
                read_local_reading(request, owner_key), _read_interactive_local(request, owner_key),
            ),
        ),
        "streak_freeze_label": {
            "ru": "Заморозка сохранила серию", "pl": "Zamrożenie uratowało serię",
            "en": "A freeze saved your streak",
        }.get(lang_code, "Заморозка сохранила серию"),
        "lessons": lessons,
        "lesson_groups": by_level,
        "preferred_level": preferred_level,
        "level_sections": [
            {
                "level": level,
                "lessons": rows,
                "units": unit_sections[level],
                "completed_count": sum(row["completed"] for row in rows),
                "lesson_count": len(rows),
                "progress_summary": progress_summary(sum(row["completed"] for row in rows), len(rows)),
                "resume": _first_pending(rows) if any(row["progress_started"] for row in rows) else None,
            }
            for level, rows in by_level.items()
        ],
        "completed_count": completed_count,
        "mastered_reading_words": mastered_words,
        "mastered_reading_label": READING_VOCAB_COPY.get(lang_code, READING_VOCAB_COPY["ru"])["mastered"],
        "total_lessons": total_lessons,
        "progress_summary": progress_summary(completed_count, total_lessons),
        "unavailable": unavailable,
        "next_lesson": next_lesson,
        "next_interactive": next_interactive,
        "adaptive_recommendation": adaptive_recommendation,
        "practical_repeat": practical_repeat,
        "mistake_count": len(load_spanish_mistakes(request, account_rows=account_rows)),
        "mistakes_url": reverse("spanish-mistakes"),
        "mistakes_label": mistake_copy()["title"],
        "pairs_url": reverse("practice-pairs"),
        "pairs_label": drill_copy()["pairs_title"],
        "shadowing_url": reverse("practice-shadowing"),
        "shadowing_label": drill_copy()["shadowing_title"],
        "phrases_to_save": [lesson for lesson in lessons if lesson["completed"] and not lesson["due"]],
        "due_lessons": due_all,
        "upcoming_lessons": upcoming_all,
    }


def _enabled():
    return settings.SPANISH_CAFE_PILOT_ENABLED or settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS


@never_cache
@require_http_methods(["GET", "POST"])
def spanish_cafe_pilot(request, lesson_id="cafe"):
    if not _enabled() or lesson_id not in BY_ID:
        raise Http404
    response = _spanish_mission(request, BY_ID[lesson_id])
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_browser_user
def _spanish_mission(request, lesson):
    from polskiflow.study_review_store import (
        complete_study_review,
        finish_study_lesson,
        import_study_review_due,
        save_study_phrase,
    )

    if (
        not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and str(request.supabase_user.id) not in settings.SPANISH_CAFE_PILOT_USERS
    ):
        raise Http404

    owner_key = _owner_key(request)
    local = _read_local(request, owner_key)
    browser = local.get(lesson.id, LocalStudy())
    key = _store_key(request)
    remote = _remote_rows(request, key)
    account = remote.get(lesson.id) if remote is not None else None
    if request.method == "GET" and request.GET.get("resume") == "1" and "phase" not in request.GET:
        completed = bool(browser.completed_on or browser.due_on or (account and (account.completed_on or account.due_on)))
        return _go(lesson, _resume_phase(browser, completed))
    today = timezone.localdate()
    phase = request.GET.get("phase", "start")
    if phase not in STEPS:
        raise Http404
    practice_review = (
        phase == "review" and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and active_code(request.supabase_user) == "es"
    )
    action_phase = "done" if practice_review else phase

    # Adopt existing signed café dates and local fallback writes without
    # overwriting an existing account review. Do it on a genuine action, not GET.
    action = request.POST.get("action") if request.method == "POST" else None
    rating = {"review_hard": "hard", "review_recalled": "recalled"}.get(action)
    is_review = action == "reviewed" or (rating is not None and settings.SPANISH_SPACED_REVIEW_ENABLED)
    if remote is not None and (
        (phase, action) == ("write", "finish")
        or (action_phase == "done" and (action == "save" or is_review))
    ):
        if browser.completed_on and not (account and account.completed_on):
            account = finish_study_lesson(*key, lesson.id, today) or account
        if browser.due_on and not (account and account.due_on):
            if lesson.id == "cafe":
                account = import_study_review_due(*key, lesson.id, browser.due_on, today) or account
            else:
                account = save_study_phrase(*key, lesson.id, today) or account

    due = (account.due_on if account else None) or browser.due_on
    completed_on = (account.completed_on if account else None) or browser.completed_on
    last_reviewed_on = account.last_reviewed_on if account and account.due_on else browser.last_reviewed_on

    if request.method == "POST":
        if action in {"start", "retry"} and action == ("retry" if phase == "retry-again" else phase):
            question_idx = 0 if action == "start" else 1
            choices = lesson.choice_groups[question_idx]
            valid_answers = {str(i) for i in range(len(choices))}
            answer = request.POST.get("answer")
            if answer not in valid_answers:
                return HttpResponseBadRequest(ui_copy()["check"])
            correct = grade_choice(
                int(answer), option_count=len(choices), correct_index=int(lesson.correct_answers[question_idx]),
            )
            target = "write" if correct else "retry" if action == "start" else "retry-again"
            local[lesson.id] = LocalStudy(
                target, completed_on, due, action if target == "write" else "", last_reviewed_on,
            )
            return _write_local(_go(lesson, target), owner_key, local)
        if action == "finish" and phase == "write":
            saved = finish_study_lesson(*key, lesson.id, today) if remote is not None else None
            if key and (not saved or not saved.completed_on):
                return _render(request, lesson, phase, due, owner_key, passed_question=browser.passed_question, sync_error=True, status=503)
            completed_on = (saved.completed_on if saved else None) or completed_on or today
            from polskiflow.learning_funnel import observe_lesson_completion

            observe_lesson_completion("es", lesson.id, acknowledged=bool(saved and saved.completed_on))
            local[lesson.id] = LocalStudy("done", completed_on, due, last_reviewed_on=last_reviewed_on)
            # A matching browser-only receipt clears a draft after this successful POST,
            # never from an old completion link. The writing itself is not submitted.
            receipt = request.POST.get("finish_receipt", "")
            suffix = f"#finished-{receipt}" if re.fullmatch(r"[a-f0-9]{32}", receipt) else ""
            return _write_local(redirect(_url(lesson, "done") + suffix), owner_key, local)
        if action == "save" and action_phase == "done" and (completed_on or due):
            destination = redirect(reverse("practice-hub") + "?view=reviews") if practice_review else _go(lesson, "done")
            if due is not None:
                return destination
            saved = save_study_phrase(*key, lesson.id, today) if remote is not None else None
            if key and (not saved or not saved.due_on):
                return _render(
                    request, lesson, "done", due, owner_key, practice_review=practice_review,
                    sync_error=True, status=503,
                )
            due = (saved.due_on if saved else None) or today + timedelta(days=1)
            local[lesson.id] = LocalStudy("done", completed_on or today, due)
            return _write_local(destination, owner_key, local)
        if is_review and action_phase == "done" and due is not None and due <= today:
            saved = None
            if remote is not None:
                saved = (
                    complete_study_review(*key, lesson.id, today, rating=rating)
                    if rating else complete_study_review(*key, lesson.id, today)
                )
            if key and (not saved or not saved.due_on or saved.due_on <= today):
                return _render(
                    request, lesson, "done", due, owner_key, account=True,
                    practice_review=practice_review, sync_error=True, status=503,
                )
            due = saved.due_on if saved else today + timedelta(days=_next_review_days(rating, due, last_reviewed_on))
            reviewed = saved.last_reviewed_on if saved else today
            local[lesson.id] = LocalStudy("done", completed_on or today, due, last_reviewed_on=reviewed)
            destination = redirect(reverse("practice-hub") + "?view=reviews") if practice_review else _go(lesson, "done")
            return _write_local(destination, owner_key, local)
        return HttpResponseBadRequest(ui_copy()["sync_error"])

    if phase == "review":
        if practice_review and (due is not None or completed_on):
            phase = "done"
        elif due is not None:
            return _go(lesson, "done")
    if phase == "done" and not (due or completed_on):
        return _go(lesson, "write")
    return _render(
        request, lesson, phase, due, owner_key,
        account=bool(account and account.due_on), passed_question=browser.passed_question,
        practice_review=practice_review, remote=remote,
    )


def _safe_vocab_return_url(request, lesson):
    candidate = request.POST.get("next", "")
    if (
        candidate
        and candidate.startswith("/")
        and not candidate.startswith("//")
        and url_has_allowed_host_and_scheme(candidate, {request.get_host()}, require_https=request.is_secure())
    ):
        parts = urlsplit(candidate)
        params = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "ref"]
        params.append(("ref", "1"))
        return urlunsplit(("", "", parts.path, urlencode(params), ""))
    return f"{_url(lesson)}?ref=1"


@never_cache
@require_POST
def spanish_vocab_toggle(request, lesson_id, index):
    if not _enabled() or lesson_id not in BY_ID:
        raise Http404
    lesson = BY_ID[lesson_id]
    if _vocab_entry(lesson, index) is None:
        raise Http404
    response = _spanish_vocab_toggle(request, lesson, index)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_browser_user
def _spanish_vocab_toggle(request, lesson, index):
    if (
        not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and str(request.supabase_user.id) not in settings.SPANISH_CAFE_PILOT_USERS
    ):
        raise Http404

    if request.POST.get("saved") not in {"0", "1"}:
        return HttpResponseBadRequest()
    return save_vocab_selection(
        request, vocab_storage_key(lesson.id, index), lesson.id, index, _safe_vocab_return_url(request, lesson),
    )


def save_vocab_selection(request, vkey, source_id, index, return_url):
    from polskiflow.study_review_store import save_study_phrase, unsave_study_phrase

    owner_key = _owner_key(request)
    vocab_local = _read_vocab_local(request, owner_key)
    key = _store_key(request)
    remote = _remote_rows(request, key)
    saved_value = request.POST.get("saved", "1")
    if saved_value not in {"0", "1"}:
        return HttpResponseBadRequest()
    current_due, reviewed, _ = _vocab_effective_state(vkey, vocab_local, remote)
    today = timezone.localdate()
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if saved_value == "0":
        if key:
            if remote is None or unsave_study_phrase(*key, vkey) is None:
                return (
                    JsonResponse({"ok": False, "error": ui_copy()["sync_error"]}, status=503)
                    if is_ajax else HttpResponse(ui_copy()["sync_error"], status=503)
                )
        vocab_local.pop(vkey, None)
        saved_now = False
    else:
        if key:
            saved = save_study_phrase(*key, vkey, today) if remote is not None else None
            if not saved or not saved.due_on:
                return (
                    JsonResponse({"ok": False, "error": ui_copy()["sync_error"]}, status=503)
                    if is_ajax else HttpResponse(ui_copy()["sync_error"], status=503)
                )
            due, reviewed = saved.due_on, saved.last_reviewed_on
        else:
            due = current_due or today + timedelta(days=1)
        vocab_local[vkey] = LocalVocab(due, reviewed)
        saved_now = True

    response = (
        JsonResponse({"ok": True, "lesson_id": source_id, "index": index, "saved": saved_now})
        if is_ajax else redirect(return_url)
    )
    return _write_vocab_local(response, owner_key, vocab_local)


@never_cache
@require_http_methods(["GET", "POST"])
def spanish_vocab_review(request, lesson_id, index):
    if not _enabled() or lesson_id not in BY_ID:
        raise Http404
    lesson = BY_ID[lesson_id]
    if _vocab_entry(lesson, index) is None:
        raise Http404
    response = _spanish_vocab_review(request, lesson, index)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_browser_user
def _spanish_vocab_review(request, lesson, index):
    if (
        not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and str(request.supabase_user.id) not in settings.SPANISH_CAFE_PILOT_USERS
    ):
        raise Http404

    entry = _vocab_entry(lesson, index)
    if entry is None:
        raise Http404
    phrase_es, meaning = entry

    owner_key = _owner_key(request)
    vocab_local = _read_vocab_local(request, owner_key)
    key = _store_key(request)
    remote = _remote_rows(request, key)
    vkey = vocab_storage_key(lesson.id, index)
    due, last_reviewed_on, in_account = _vocab_effective_state(vkey, vocab_local, remote)
    today = timezone.localdate()

    if request.method == "POST":
        action = request.POST.get("action")
        rating = {"review_hard": "hard", "review_recalled": "recalled"}.get(action)
        is_review = action == "reviewed" or (rating is not None and settings.SPANISH_SPACED_REVIEW_ENABLED)
        if is_review and due is not None and due <= today:
            response = finish_vocab_review(request, owner_key, vocab_local, remote, key, vkey, due, last_reviewed_on, today, rating)
            if response is not None:
                return response
            return _render(
                request, lesson, "done", due, owner_key, account=True,
                practice_review=True, sync_error=True, status=503,
                remote=remote, is_vocab_review=True,
                vocab_phrase_es=phrase_es, vocab_meaning=meaning,
            )
        return HttpResponseBadRequest(ui_copy()["sync_error"])

    phase = "done" if due is not None else "review"
    return _render(
        request, lesson, phase, due, owner_key,
        account=in_account, practice_review=True, remote=remote,
        is_vocab_review=True, vocab_phrase_es=phrase_es, vocab_meaning=meaning,
    )


def finish_vocab_review(request, owner_key, vocab_local, remote, key, vkey, due, last_reviewed, today, rating):
    from polskiflow.study_review_store import complete_study_review

    saved = None
    if key and remote is not None:
        options = {"rating": rating} if rating else {}
        saved = complete_study_review(*key, vkey, today, **options)
    if key and (not saved or not saved.due_on or saved.due_on <= today):
        return None
    next_due = saved.due_on if saved else today + timedelta(days=_next_review_days(rating, due, last_reviewed))
    vocab_local[vkey] = LocalVocab(next_due, saved.last_reviewed_on if saved else today)
    return _write_vocab_local(redirect(reverse("practice-hub") + "?view=reviews"), owner_key, vocab_local)


def _completion_followup(request, lesson):
    state = spanish_study_state(request)
    if state["unavailable"]:
        return None
    target = next_mission_after(lesson, state["lesson_groups"], state["preferred_level"])
    if target:
        return {**target, "resuming": target["progress_started"]}
    return {"practice_url": reverse("practice-hub")}


_OFFLINE_FINISH = {
    "ru": "Нет сети. Урок не отправлен. Не закрывай вкладку и попробуй снова, когда появится связь.",
    "pl": "Brak połączenia. Lekcja nie została wysłana. Zostaw tę kartę otwartą i spróbuj ponownie po odzyskaniu połączenia.",
    "en": "You're offline. The lesson wasn't sent. Keep this tab open and try again when you're back online.",
}


_WRITING_SELF_CHECK = {
    "ru": {
        "note": "Приложение не оценивает черновик. Сравни свой вариант с примером: совпадать дословно не нужно.",
        "title": "Образец и самопроверка",
        "fallback": ("Понятно, чего ты хочешь или о чём сообщаешь?", "Проверь слова по образцу и перечитай фразу."),
    },
    "pl": {
        "note": "Aplikacja nie ocenia szkicu. Porównaj z przykładem: nie musi brzmieć identycznie.",
        "title": "Przykład i samodzielne sprawdzenie",
        "fallback": ("Czy wiadomo, o co prosisz lub co chcesz przekazać?", "Porównaj słowa z przykładem i przeczytaj zdanie jeszcze raz."),
    },
    "en": {
        "note": "The app doesn't grade this draft. Compare it with the example; it doesn't need to match word for word.",
        "title": "Example and self-check",
        "fallback": ("Is it clear what you're asking or telling someone?", "Check your words against the example and reread the sentence."),
    },
}


def _render(
    request, lesson, phase, due, owner_key, *,
    account=False, passed_question="", practice_review=False, sync_error=False, status=200,
    remote=None, is_vocab_review=False, vocab_phrase_es="", vocab_meaning="",
):
    labels = lesson.localized()
    ui = ui_copy(lesson)
    self_check = None
    if phase == "write":
        copy = _WRITING_SELF_CHECK.get(interface_language(), _WRITING_SELF_CHECK["ru"])
        self_check = {
            **copy,
            "checks": labels["write_checklist"] or (labels["write_check"], *copy["fallback"]),
        }
    question_key = "retry" if phase == "retry-again" else phase
    question_index = {"start": 0, "retry": 1}.get(question_key)
    review_ready = due is not None and due <= timezone.localdate()
    compact_lesson_start = (
        phase == "start" and not review_ready and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and active_code(request.supabase_user) == "es"
    )
    compact_writing = (
        phase == "write" and not review_ready and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and active_code(request.supabase_user) == "es"
    )
    compact_completion = (
        phase == "done" and not practice_review and not review_ready and not sync_error
        and not is_vocab_review
        and settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS and active_code(request.supabase_user) == "es"
    )
    followup = _completion_followup(request, lesson) if compact_completion else None
    lesson_bridge = None
    if compact_completion:
        from polskiflow.course_navigation import ReadingOrigin
        from polskiflow.spanish_interactive import completed_interactive_keys, next_lesson_drill
        from polskiflow.spanish_reading import pending_lesson_reading

        drill = next_lesson_drill(lesson, completed_interactive_keys(request, remote))
        if drill:
            lesson_bridge = {**drill, "drill": True}
        else:
            reading = pending_lesson_reading(request, lesson.id, remote, origin=ReadingOrigin("lesson", lesson.id))
            if reading:
                lesson_bridge = {"url": reading["url"], "title": reading["label"], "icon": "book"}
    vocab_items = []
    if not is_vocab_review and labels.get("vocab"):
        vocab_local = _read_vocab_local(request, owner_key)
        vocab_items = [
            {
                "index": idx,
                "phrase_es": phrase_es,
                "meaning": meaning,
                "saved": _vocab_effective_state(vocab_storage_key(lesson.id, idx), vocab_local, remote)[0] is not None,
            }
            for idx, (phrase_es, meaning) in enumerate(labels["vocab"])
        ]
    return render(request, "spanish_cafe_pilot.html", {
        "study_learn_url": learn_level_url(lesson.level),
        "compact_lesson_start": compact_lesson_start,
        "compact_writing": compact_writing,
        "writing_self_check": self_check,
        "offline_finish_notice": _OFFLINE_FINISH.get(interface_language(), _OFFLINE_FINISH["ru"]),
        "compact_completion": compact_completion,
        "phase": phase,
        "answer_feedback": answer_feedback(lesson, passed_question) if phase == "write" else "",
        "open_to_learners": settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS,
        "lesson": lesson,
        "labels": labels,
        "phrase_builder": phrase_builder_context(lesson.id) if phase == "write" else None,
        "listening_gap": listening_gap_context(lesson) if phase == "write" else None,
        "roleplay": roleplay_context(lesson.id) if phase == "write" else None,
        "ui": ui,
        "question_key": question_key,
        "question": labels[f"{question_key}_question"] if question_index is not None else "",
        "choices": lesson.choice_groups[question_index] if question_index is not None else (),
        "due": due,
        "due_label": date_format(due, "SHORT_DATE_FORMAT") if due else "",
        "review_ready": review_ready,
        "spaced_review": settings.SPANISH_SPACED_REVIEW_ENABLED,
        "completion_followup": followup,
        "lesson_bridge": lesson_bridge,
        "practice_review": practice_review,
        "navigation_section_override": "practice" if practice_review else "",
        "start_url": _url(lesson),
        "draft_key": f"lingoflow.es.{owner_key[:24]}.{lesson.id}",
        "review_in_account": account,
        "sync_error": sync_error,
        "vocab_items": vocab_items,
        "vocab_reference_open": request.GET.get("ref") == "1",
        "is_vocab_review": is_vocab_review,
        "vocab_phrase_es": vocab_phrase_es,
        "vocab_meaning": vocab_meaning,
        "vocab_recall": ui["vocab_recall"].format(meaning=vocab_meaning) if is_vocab_review else "",
    }, status=status)


@never_cache
@require_http_methods(["GET", "POST"])
def spanish_guest_demo(request):
    """Try the café dialogue and phrase builder without saving study progress."""
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    choices = CAFE.choice_groups[0]
    valid_answers = {str(i) for i in range(len(choices))}
    answer = request.POST.get("answer") if request.method == "POST" else None
    if request.method == "POST" and answer not in valid_answers:
        return HttpResponseBadRequest(ui_copy()["check"])
    correct = CAFE.correct_answers[0]
    passed = answer == correct
    from polskiflow.public_views import demo_nav_items
    response = render(request, "spanish_guest_demo.html", {
        "lesson": CAFE,
        "labels": CAFE.localized(),
        "choices": choices,
        "ui": ui_copy(),
        "result": "correct" if passed else "wrong" if answer in valid_answers else "",
        "answer_feedback": answer_feedback(CAFE, "start") if passed else "",
        "demo_nav": demo_nav_items("es"),
        "trial_next": trial_next(interface_language(), "es") if passed and not request.supabase_user else None,
        "continue_url": _url(CAFE, "write") if passed else _url(CAFE),
    })
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
