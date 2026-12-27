"""Browser views for the transitional Django authentication flow."""

from collections import Counter
from dataclasses import replace
from datetime import datetime, time, timedelta, timezone as datetime_timezone
from functools import partial, wraps
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext, get_language
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST
from polskiflow.parallel_reads import parallel_reads
from polskiflow.domain.mistake_review_focus import FOCUS_ID_BY_PROMPT, REVIEW_FOCUS
from polskiflow.mistake_store import load_mistakes
from polskiflow.mistake_catalog import reviewable_mistake_prompts
from polskiflow.b2_listening_store import load_listening_results
from polskiflow.domain.b2_listening_followup import followup as b2_listening_followup

from polskiflow.auth import (
    SupabaseAuthError,
    SupabaseUser,
    clear_auth_cookies,
    set_auth_cookies,
    sign_in,
    sign_out,
    sign_up,
    request_password_reset,
    resend_signup_confirmation,
    update_password,
    update_study_language,
    set_study_language_receipt,
    update_spanish_level,
    update_polish_exam_goal,
)
from polskiflow.auth_mail import mail_copy, report_mail_failure
from polskiflow.b1_mock_store import load_b1_mock_attempts
from polskiflow.canonical_host import email_callback_url
from polskiflow.utm import clear_utm_cookie, extract_utm, read_utm_cookie
from polskiflow.practice_preferences import excluded_practice_topics, persist_practice_topics, set_practice_topics
from polskiflow.practice_preference_store import save_practice_preferences
from polskiflow.domain.practice_recommendations import practice_recommendation
from polskiflow.domain.daily_goal import DAILY_GOAL_MINUTES, minutes_from_legacy_lessons, legacy_lessons_from_minutes
from polskiflow.content import course_topics, tasks
from polskiflow import study_mode
from polskiflow.dictionary_store import load_personal_words
from polskiflow.italian_pilot import ITALIAN_PILOT_ID, clear_italian_web, italian_pilot_allowed, italian_public_entry_enabled, select_italian_web
from polskiflow.lesson_draft_store import load_latest_lesson_draft
from polskiflow.domain.auth_rate_limit import consume_auth_attempt
from polskiflow.domain.b1_exam_prep import b1_mock_total, build_b1_exam_prep, build_b1_module_results
from polskiflow.domain.daily_plan import DAILY_TIME_MODES, build_daily_plan, count_due_words, daily_plan_progress
from polskiflow.domain.password_policy import password_error
from polskiflow.progress_store import (
    load_dashboard_progress, load_profile_display_name, load_profile_level,
    save_profile_display_name, save_profile_settings,
)
from polskiflow.today_snapshot_store import load_today_snapshot

_DEFAULT_TODAY_LOADERS = (
    load_dashboard_progress,
    load_personal_words,
    load_latest_lesson_draft,
    load_mistakes,
)
from polskiflow.privacy_export_store import load_privacy_export
from polskiflow.reading_bookmark_store import load_reading_bookmarks
from polskiflow.reminder_preference_store import load_reminder_preferences, save_reminder_preferences


PROFILE_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

_LAZY_PRACTICE_DATA = frozenset({
    "WRITING_PROMPTS",
    "LISTENING_ITEMS",
    "LISTENING_DIALOGUE",
    "LISTENING_B1",
    "LISTENING_B2",
})


def __getattr__(name: str):
    if name in _LAZY_PRACTICE_DATA:
        from polskiflow import polish_practice_data

        return getattr(polish_practice_data, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

def select_cefr_level(request: HttpRequest, profile_level: str) -> str:
    """Prefer an explicit valid filter, otherwise use the learner's level."""

    fallback_level = (
        profile_level.upper()
        if isinstance(profile_level, str) and profile_level.upper() in PROFILE_LEVELS
        else "A1"
    )
    requested_level = request.GET.get("level")
    if requested_level is None:
        return fallback_level
    requested_level = requested_level.upper()
    return requested_level if requested_level in PROFILE_LEVELS else fallback_level


def require_browser_user(view):
    @wraps(view)
    def protected(request: HttpRequest, *args, **kwargs):
        if request.supabase_user is None:
            login_url = reverse("login")
            query = urlencode({"next": request.get_full_path()})
            return redirect(f"{login_url}?{query}")
        return view(request, *args, **kwargs)

    return protected


def _spanish_study_destination(next_url: str) -> bool:
    from polskiflow.spanish_lessons import LESSONS

    path = urlsplit(next_url).path
    return path == reverse("spanish-guest-demo") or any(path == reverse(lesson.route) for lesson in LESSONS)


def _italian_start_url():
    return reverse("study-language-preferences") + "?start=italian"


def _italian_study_destination(next_url):
    return next_url == _italian_start_url() or next_url == reverse("italian-guest-demo")


def _english_study_destination(next_url: str) -> bool:
    return urlsplit(next_url).path == reverse("english-guest-demo")


_RECOVERY_RETURN_COOKIE = "web_recovery_return"
_RECOVERY_RETURN_SALT = "lingoflow.web-recovery-return"
# Keep the course destination for a same-browser recovery without changing
# Supabase's approved callback URL or storing an email or token.
_RECOVERY_RETURN_AGE = 3600


def _signup_confirmation_url(request: HttpRequest, destination: str) -> str:
    """Use the same safe, canonical entry link for first and repeat messages."""
    query = urlencode({"next": destination})
    return email_callback_url(request, f"{reverse('login')}?{query}")


def _signed_in_destination(next_url: str, user: SupabaseUser) -> str:
    # Old resend emails can still send Spanish learners to Polish-only setup.
    if (study_mode.enabled() and user.study_language in study_mode.available_codes()
            and user.study_language != "pl" and urlsplit(next_url).path == reverse("onboarding")):
        return reverse("home")
    return next_url


@require_http_methods(["GET", "HEAD", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    next_url = _safe_next(request)
    italian_start = italian_public_entry_enabled() and _italian_study_destination(next_url)
    if request.supabase_user is not None:
        return redirect(_italian_start_url() if italian_start else "home")
    if italian_start:
        next_url = _italian_start_url()
    context = {"mode": "login", "next": next_url, "confirmation_next": next_url}
    if italian_start:
        context["guest_demo_url"] = reverse("italian-guest-demo")
    if settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS and _spanish_study_destination(next_url):
        context["guest_demo_url"] = reverse("spanish-guest-demo")
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        if not email or not password:
            context["error"] = "Укажите email и пароль"
        elif not (rate := consume_auth_attempt(request, "login", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/form.html", rate[1])
        else:
            try:
                session = sign_in(email, password)
            except SupabaseAuthError as error:
                context["error"] = str(error)
                context["email"] = email
                context["confirmation_pending"] = (
                    error.code == "email_not_confirmed" or str(error) == "Email not confirmed"
                )
                if context["confirmation_pending"]:
                    context["mail_hint"] = mail_copy("hint")
            else:
                response = redirect(_signed_in_destination(next_url, session.user))
                if italian_start and italian_pilot_allowed(session.user):
                    response = redirect("home")
                    select_italian_web(response, session.user)
                set_auth_cookies(response, session)
                return response
    return render(request, "auth/form.html", context)


@require_http_methods(["GET", "POST"])
def register_view(request: HttpRequest) -> HttpResponse:
    if request.supabase_user is not None:
        return redirect("home")

    next_url = _safe_next(request)
    destination = next_url if next_url != "/" else reverse("onboarding")
    context = {"mode": "register", "next": next_url}
    language = "pl"
    available = study_mode.available_codes()
    italian_signup = italian_public_entry_enabled()
    registration_codes = available | ({ITALIAN_PILOT_ID} if italian_signup else set())
    if study_mode.enabled():
        requested_course = request.GET.get("course", "").strip()
        suggested = (
            requested_course if requested_course in registration_codes
            else ITALIAN_PILOT_ID if italian_signup and _italian_study_destination(next_url)
            else "en" if "en" in registration_codes and _english_study_destination(next_url)
            else "es" if _spanish_study_destination(next_url) else "pl"
        )
        language = request.POST.get("study_language", suggested) if request.method == "POST" else suggested
        if request.method != "POST" and language not in registration_codes:
            language = "pl"
        context["study_choice"] = study_mode.preference_context(request, selected=language, signup=True)
        context["spanish_guest_available"] = "es" in available
        context["italian_guest_available"] = italian_signup
        context["english_guest_available"] = "en" in available
        if language == ITALIAN_PILOT_ID and italian_signup:
            context["guest_demo_url"] = reverse("italian-guest-demo")
            destination = _italian_start_url()
        elif language == "es" and "es" in available:
            context["guest_demo_url"] = reverse("spanish-guest-demo")
            destination = next_url if suggested == "es" else reverse("home")
        elif language == "en" and "en" in available:
            context["guest_demo_url"] = reverse("english-guest-demo")
            destination = reverse("home")
        elif suggested != "pl" or _italian_study_destination(next_url):
            destination = reverse("onboarding")
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        context["email"] = email
        if not email or not password:
            context["error"] = "Укажите email и пароль"
        elif error := password_error(password):
            context["error"] = error
        elif study_mode.enabled() and language not in registration_codes:
            context["error"] = context["study_choice"]["copy"]["invalid"]
        elif not (rate := consume_auth_attempt(request, "register", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/form.html", rate[1])
        else:
            try:
                welcome_login = _signup_confirmation_url(request, destination)
                options: dict[str, object] = {"study_language": "pl" if language == ITALIAN_PILOT_ID else language} if study_mode.enabled() else {}
                if utm := (extract_utm(request) or read_utm_cookie(request)):
                    options["utm"] = utm
                session = sign_up(
                    email, password, email_redirect_to=welcome_login, **options
                )
            except SupabaseAuthError as error:
                category = report_mail_failure("register", error)
                context["error"] = mail_copy("limited") if category == "email_rate_limit" else str(error)
            else:
                if session is None:
                    context["message"] = (
                        "Аккаунт создан. Подтвердите email, затем войдите."
                    )
                    context["mail_hint"] = mail_copy("hint")
                    context["confirmation_pending"] = True
                    context["confirmation_next"] = destination
                else:
                    response = redirect(destination)
                    if language == ITALIAN_PILOT_ID and italian_pilot_allowed(session.user):
                        response = redirect("home")
                        select_italian_web(response, session.user)
                    set_auth_cookies(response, session)
                    clear_utm_cookie(response)
                    return response
    return render(request, "auth/form.html", context)


@require_http_methods(["GET", "POST"])
def forgot_password(request: HttpRequest) -> HttpResponse:
    context = {"mode": "forgot", "next": _safe_next(request)}
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        context["email"] = email
        if not email:
            context["error"] = "Укажите email"
        elif not (rate := consume_auth_attempt(request, "forgot", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/recovery.html", rate[1])
        else:
            try:
                request_password_reset(email, email_callback_url(request, reverse("reset-password")))
            except SupabaseAuthError as error:
                report_mail_failure("forgot", error)
            context["mail_status"] = mail_copy("forgot")
            context["mail_hint"] = mail_copy("hint")
            response = _no_store(render(request, "auth/recovery.html", context))
            destination = context["next"]
            if (destination != "/" and destination.startswith("/") and not destination.startswith("//")
                    and "\\" not in destination and len(destination) <= 1024):
                response.set_signed_cookie(
                    _RECOVERY_RETURN_COOKIE, destination, salt=_RECOVERY_RETURN_SALT,
                    max_age=_RECOVERY_RETURN_AGE, path=reverse("reset-password"),
                    secure=settings.AUTH_COOKIE_SECURE, httponly=True, samesite="Lax",
                )
            else:
                response.delete_cookie(_RECOVERY_RETURN_COOKIE, path=reverse("reset-password"), samesite="Lax")
            return response
    return _no_store(render(request, "auth/recovery.html", context))


@require_http_methods(["GET", "POST"])
def reset_password(request: HttpRequest) -> HttpResponse:
    destination = request.get_signed_cookie(
        _RECOVERY_RETURN_COOKIE, default="/", salt=_RECOVERY_RETURN_SALT, max_age=_RECOVERY_RETURN_AGE,
    )
    context = {"mode": "reset", "next": destination}
    if request.method == "POST":
        token = request.POST.get("recovery_token", "")
        context["recovery_token"] = token
        password = request.POST.get("password", "")
        confirmation = request.POST.get("password_confirmation", "")
        if not token:
            context["error"] = "Ссылка восстановления недействительна или устарела"
        elif password != confirmation:
            context["error"] = "Пароли не совпадают"
        elif error := password_error(password):
            context["error"] = error
        else:
            try:
                update_password(token, password)
            except SupabaseAuthError as error:
                context["error"] = str(error)
            else:
                query = {"password_reset": 1}
                if destination != "/":
                    query["next"] = destination
                response = redirect(f"{reverse('login')}?{urlencode(query)}")
                response.delete_cookie(_RECOVERY_RETURN_COOKIE, path=reverse("reset-password"), samesite="Lax")
                clear_auth_cookies(response)
                response["Cache-Control"] = "private, no-store"
                return response
    return _no_store(render(request, "auth/recovery.html", context))


@require_http_methods(["GET", "POST"])
def resend_confirmation(request: HttpRequest) -> HttpResponse:
    next_url = _safe_next(request)
    context = {"mode": "resend", "next": next_url}
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        context["email"] = email
        if not email:
            context["error"] = "Укажите email"
        elif not (rate := consume_auth_attempt(request, "resend", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/recovery.html", rate[1])
        else:
            try:
                resend_signup_confirmation(email, _signup_confirmation_url(request, next_url))
            except SupabaseAuthError as error:
                report_mail_failure("resend", error)
            context["mail_status"] = mail_copy("resend")
            context["mail_hint"] = mail_copy("hint")
    return _no_store(render(request, "auth/recovery.html", context))


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    if request.supabase_access_token:
        try:
            sign_out(request.supabase_access_token)
        except SupabaseAuthError:
            pass
    response = redirect("login")
    clear_auth_cookies(response)
    clear_italian_web(response, request)
    return response


@require_http_methods(["GET", "HEAD"])
def home(request: HttpRequest) -> HttpResponse:
    if request.supabase_user is None:
        return _no_store(login_view(request))
    catalog = tasks()
    account = (request.supabase_access_token, request.supabase_user.id)
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    snapshot = None
    if (
        load_dashboard_progress,
        load_personal_words,
        load_latest_lesson_draft,
        load_mistakes,
    ) == _DEFAULT_TODAY_LOADERS:
        snapshot = load_today_snapshot(*account, fallback_name)
    if snapshot is not None:
        plan_result = _build_daily_plan_result(
            request, catalog, snapshot.dashboard, snapshot.personal_words
        )
        draft = snapshot.latest_draft
        mistake_rows = snapshot.mistakes
    else:
        plan_result, draft, mistake_rows = parallel_reads(
            partial(_daily_plan, request, catalog),
            partial(load_latest_lesson_draft, *account),
            partial(load_mistakes, *account),
        )
    dashboard, lesson_tasks, completed_count, progress_percent, plan_minutes, due_words = plan_result
    polish_exam_goal = request.supabase_user.polish_exam_goal
    b1_module_results = build_b1_module_results(
        dashboard.recent_completion_results, catalog
    ) if polish_exam_goal and dashboard.level == "B1" and dashboard.available else ()
    b2_followup = None
    weekly_mock_attempted = False
    weekly_mock_score = None
    previous_week_mock_score = None
    if polish_exam_goal and dashboard.level == "B1":
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        previous_week = (
            timezone.make_aware(datetime.combine(week_start - timedelta(days=7), time.min)),
            timezone.make_aware(datetime.combine(week_start, time.min)),
        )
        mock_attempts, previous_attempts = parallel_reads(
            partial(load_b1_mock_attempts, *account, limit=1),
            partial(load_b1_mock_attempts, *account, limit=1, window=previous_week),
        )
        if previous_attempts:
            previous_week_mock_score = b1_mock_total(previous_attempts[0])
        if mock_attempts:
            value = mock_attempts[0].get("attempted_at")
            try:
                timestamp = parse_datetime(value) if isinstance(value, str) else None
            except ValueError:
                timestamp = None
            if timestamp and timezone.is_aware(timestamp):
                attempted_on = timezone.localdate(timestamp)
                weekly_mock_attempted = attempted_on <= today and attempted_on.isocalendar()[:2] == today.isocalendar()[:2]
        if weekly_mock_attempted:
            weekly_mock_score = b1_mock_total(mock_attempts[0])
    elif dashboard.level == 'B2':
        listening_results, excluded = parallel_reads(
            partial(load_listening_results, request.supabase_access_token, request.supabase_user.id),
            partial(excluded_practice_topics, request),
        )
        if listening_results and 'remote-work' not in excluded:
            b2_followup = b2_listening_followup(listening_results[0])
            if b2_followup and b2_followup["passed"]:
                b2_followup = None
    weekly_mock_delta = None
    if weekly_mock_score and previous_week_mock_score:
        delta = weekly_mock_score["correct"] - previous_week_mock_score["correct"]
        weekly_mock_delta = f"{delta:+d}" if delta else "0"
    lesson_map = {item["id"]: item for item in catalog}
    mistakes = reviewable_mistake_prompts(mistake_rows)
    mistake_count = len(mistakes)
    recommended_focus = None
    focus_counts = Counter(
        FOCUS_ID_BY_PROMPT[prompt] for prompt in mistakes.values() if prompt in FOCUS_ID_BY_PROMPT
    )
    if focus_counts:
        focus_id = min(focus_counts, key=lambda key: (-focus_counts[key], key))
        recommended_focus = {
            "id": focus_id, "title": REVIEW_FOCUS[focus_id][0], "count": focus_counts[focus_id],
        }
    draft_lesson = lesson_map.get(draft.get("lesson_id")) if isinstance(draft, dict) else None
    resume_lesson = None
    if draft_lesson and draft_lesson["id"] not in dashboard.all_completed_lesson_ids:
        try:
            step = max(1, int(draft.get("step_index", 0)) + 1)
        except (TypeError, ValueError):
            step = 1
        resume_lesson = {**draft_lesson, "step": step}
    raw_recent = dashboard.recent_daily_completion_counts[-7:]
    if len(raw_recent) < 7:
        raw_recent = (0,) * (7 - len(raw_recent)) + tuple(raw_recent)
    recent_7_days = tuple(
        {"count": count, "active": count > 0, "is_today": idx == 6}
        for idx, count in enumerate(raw_recent)
    )
    streak_strip_labels = {
        "ru": "Активность за последние 7 дней",
        "pl": "Aktywność z ostatnich 7 dni",
        "en": "Activity over the last 7 days",
    }
    locale_code = (get_language() or "ru").split("-", 1)[0]
    level_tasks = [item for item in catalog if item.get("level") == dashboard.level]
    level_total = len(level_tasks)
    level_completed = sum(1 for item in level_tasks if item["id"] in dashboard.all_completed_lesson_ids)
    level_progress = (
        {
            "level": dashboard.level,
            "completed": level_completed,
            "total": level_total,
            "percent": round((level_completed / level_total) * 100),
            "label": {
                "ru": f"Уровень {dashboard.level} · {level_completed} из {level_total}",
                "pl": f"Poziom {dashboard.level} · {level_completed} z {level_total}",
                "en": f"Level {dashboard.level} · {level_completed} of {level_total}",
            }.get(locale_code, f"Уровень {dashboard.level} · {level_completed} из {level_total}"),
        }
        if dashboard.available and level_total
        else None
    )
    from polskiflow.adaptive_plan import build_adaptive_recommendation
    from polskiflow.practical_repeat import polish_repeat

    adaptive_recommendation = build_adaptive_recommendation(
        dashboard=dashboard,
        lesson_map=lesson_map,
        mistake_count=mistake_count,
        recommended_focus=recommended_focus,
        due_words=due_words,
        locale=locale_code,
    )
    practical_repeat = polish_repeat(
        dashboard, lesson_map, today=timezone.now().astimezone(datetime_timezone.utc).date(), locale=locale_code,
        exclude=(
            (adaptive_recommendation or {}).get("url"),
            reverse("lesson", args=[resume_lesson["id"]]) if resume_lesson else None,
        ),
    )
    from polskiflow.content import flashcards
    from polskiflow.domain.flashcard_audio import flashcard_audio_url

    audio_lessons = [item["id"] for item in lesson_tasks if item.get("kind") == "words" and not item["completed"]]
    audio_prefetch = [
        url for lesson_id in audio_lessons[:2] for card in flashcards(lesson_id)[:2]
        if (url := flashcard_audio_url(card["polish"]))
    ]
    return _no_store(render(
        request,
        "home.html",
        {
            "user": request.supabase_user,
            "dashboard": dashboard,
            "recent_7_days": recent_7_days,
            "pwa_audio_prefetch": audio_prefetch,
            "streak_strip_label": streak_strip_labels.get(locale_code, streak_strip_labels["ru"]),
            "streak_freeze_label": {
                "ru": "Заморозка сохранила серию", "pl": "Zamrożenie uratowało serię",
                "en": "A freeze saved your streak",
            }.get(locale_code, "Заморозка сохранила серию"),
            "level_progress": level_progress,
            "adaptive_recommendation": adaptive_recommendation,
            "practical_repeat": practical_repeat,
            "tasks": lesson_tasks,
            "daily_start_task": next((task for task in lesson_tasks if not task["completed"]), lesson_tasks[0] if lesson_tasks else None),
            "completed_count": completed_count,
            "progress_percent": progress_percent,
            "plan_minutes": plan_minutes,
            "plan_estimated_minutes": daily_plan_progress(lesson_tasks)["estimated_minutes"],
            "completed_estimated_minutes": daily_plan_progress(lesson_tasks)["completed_estimated_minutes"],
            "plan_time_modes": DAILY_TIME_MODES,
            "resume_lesson": resume_lesson,
            "mistake_count": mistake_count,
            "polish_repeat_count": _combined_repeat_count(due_words, mistake_count, mistake_rows),
            "polish_due_words": due_words or 0,
            "polish_exam_goal": polish_exam_goal,
            "recommended_focus": recommended_focus,
            "weekly_mock_attempted": weekly_mock_attempted,
            "weekly_mock_score": weekly_mock_score,
            "previous_week_mock_score": previous_week_mock_score,
            "weekly_mock_delta": weekly_mock_delta,
            "b2_followup": b2_followup,
            "b1_exam_prep": build_b1_exam_prep(
                timezone.localdate(), b1_module_results
            )
            if polish_exam_goal and dashboard.level == "B1"
            else None,
        },
    ))


@require_browser_user
def daily_tasks(request: HttpRequest) -> HttpResponse:
    query = request.GET.urlencode()
    target = reverse("home")
    if query:
        target = f"{target}?{query}"
    return redirect(f"{target}#daily-tasks")


@require_browser_user
@require_http_methods(["GET", "POST"])
def practice_hub(request: HttpRequest) -> HttpResponse:
    """Keep optional training modes discoverable without bloating the course catalog."""
    if request.method == "POST":
        if request.POST.get("form_action") == "polish_exam_goal":
            value = request.POST.get("polish_exam_goal")
            if value not in {"on", "off"}:
                return _no_store(HttpResponse(status=400))
            exam_page = request.POST.get("return_to") == "b1-exam-prep"
            target = reverse("b1-exam-prep" if exam_page else "practice-hub")
            anchor = "#exam-preference" if exam_page else ""
            try:
                update_polish_exam_goal(request.supabase_access_token, value == "on")
            except SupabaseAuthError:
                return _no_store(redirect(f"{target}?exam_goal_error=1{anchor}"))
            return _no_store(redirect(f"{target}{anchor}"))
        response = redirect("practice-hub")
        response["Cache-Control"] = "private, no-store"
        if not persist_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on"):
            return _no_store(redirect(f"{reverse('system-settings')}?practice_sync_error=1#practice-topics-settings"))
        return response
    excluded_topics = excluded_practice_topics(request)
    account = (request.supabase_access_token, request.supabase_user.id)
    dashboard, words, mistakes = parallel_reads(
        partial(load_dashboard_progress, *account, (request.supabase_user.email or "ученик").split("@", 1)[0]),
        partial(load_personal_words, *account),
        partial(load_mistakes, *account),
    )
    now = timezone.localdate()
    due_words = count_due_words(words, now) if words is not None else None
    mistake_count = len(reviewable_mistake_prompts(mistakes))
    polish_exam_goal = request.supabase_user.polish_exam_goal
    recommendation = practice_recommendation(dashboard.level, now, excluded_topics)
    if recommendation and not polish_exam_goal and recommendation["href"].startswith("/exam/b1/"):
        recommendation = None
    if dashboard.level == 'B2' and 'remote-work' not in excluded_topics:
        results = load_listening_results(request.supabase_access_token, request.supabase_user.id)
        followup = b2_listening_followup(results[0]) if results else None
        if followup and not followup['passed']:
            recommendation = {'title': 'Повторить аудирование B2' if followup['due'] else followup['title'],
                              'href': followup['repeat_href'] if followup['due'] else followup['href']}
    from polskiflow.practice_drills import drill_copy
    return _no_store(render(request, "practice.html", {
        "selected_level": dashboard.level,
        "exclude_remote_work": "remote-work" in excluded_topics,
        "drill_copy": drill_copy(),
        "recommendation": recommendation,
        "polish_repeat_count": _combined_repeat_count(due_words, mistake_count, mistakes),
        "polish_due_words": due_words,
        "polish_mistake_count": mistake_count if mistakes is not None else None,
        "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
    }))


def _combined_repeat_count(due_words, mistake_count, mistakes):
    if due_words is None or mistakes is None:
        return None
    return due_words + mistake_count


@require_browser_user
@require_http_methods(["GET", "POST"])
def study_language_preferences(request: HttpRequest) -> HttpResponse:
    if not study_mode.enabled():
        raise Http404
    from polskiflow.package_level import PACKAGE_COURSE_LEVELS, package_course_level, set_package_course_level
    from polskiflow.spanish_level import set_spanish_level_receipt, spanish_level_preference

    start_param = (request.GET.get("start") or "").strip().lower()
    requested_start = None
    if start_param == "italian" and italian_pilot_allowed(request.supabase_user):
        requested_start = ITALIAN_PILOT_ID
    elif start_param == "english":
        requested_start = "en"
    elif start_param == "spanish":
        requested_start = "es"
    italian_start = requested_start == ITALIAN_PILOT_ID
    context = study_mode.preference_context(request, web=True, selected=requested_start)
    active_code = requested_start or study_mode.active_web_code(request)
    pl_level = load_profile_level(request.supabase_access_token, request.supabase_user.id) or "A1"
    course_levels = {
        "pl": pl_level,
        "es": spanish_level_preference(request) or "A1",
        "it-pilot": package_course_level(request, "it-pilot"),
        "en": package_course_level(request, "en"),
    }
    selected_level = course_levels.get(active_code, "A1")
    status = 200
    if request.method == "POST":
        language = request.POST.get("study_language")
        requested_level = request.POST.get("level", "").strip().upper()
        destination = _polish_mode_return_to(request) if language == "pl" else _shared_surface_return_to(request)
        if language == ITALIAN_PILOT_ID and italian_pilot_allowed(request.supabase_user):
            if requested_level and requested_level not in PACKAGE_COURSE_LEVELS:
                context["error"] = "Выберите уровень от A1 до B2"
                status = 400
            else:
                response = redirect(destination)
                select_italian_web(response, request.supabase_user)
                if requested_level in PACKAGE_COURSE_LEVELS:
                    set_package_course_level(response, request, ITALIAN_PILOT_ID, requested_level)
                return _no_store(response)
        elif language not in (course["code"] for course in context["courses"]):
            context["error"] = context["copy"]["invalid"]
            status = 400
        elif language == "pl" and requested_level and requested_level not in PROFILE_LEVELS:
            context["error"] = "Выберите уровень от A1 до C2"
            status = 400
        elif language in {"es", "en"} and requested_level and requested_level not in PACKAGE_COURSE_LEVELS:
            context["error"] = "Выберите уровень от A1 до B2"
            status = 400
        else:
            try:
                update_study_language(request.supabase_access_token, language)
                if language == "es" and requested_level in PACKAGE_COURSE_LEVELS:
                    update_spanish_level(request.supabase_access_token, requested_level)
            except SupabaseAuthError:
                context["error"] = context["copy"]["error"]
                status = 503
            else:
                if language == "pl" and requested_level in PROFILE_LEVELS:
                    dashboard = load_dashboard_progress(
                        request.supabase_access_token,
                        request.supabase_user.id,
                        (request.supabase_user.email or "ученик").split("@", 1)[0],
                    )
                    save_profile_settings(
                        request.supabase_access_token,
                        request.supabase_user.id,
                        None,
                        requested_level,
                        dashboard.daily_goal_lessons,
                    )
                response = redirect(destination)
                if language == "es" and requested_level in PACKAGE_COURSE_LEVELS:
                    set_spanish_level_receipt(response, request, requested_level)
                elif language == "en" and requested_level in PACKAGE_COURSE_LEVELS:
                    set_package_course_level(response, request, "en", requested_level)
                set_study_language_receipt(response, request, language)
                clear_italian_web(response, request)
                return _no_store(response)
    return _no_store(render(request, "study_language_preferences.html", {
        "study_choice": context,
        "italian_first_start": italian_start,
        "profile_levels": PROFILE_LEVELS,
        "selected_course_level": selected_level,
        "selected_level": selected_level,
        "course_levels": course_levels,
    }, status=status))


def _shared_surface_return_to(request):
    target = request.POST.get("return_to", "")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return reverse("home")
    try:
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or resolve(parts.path).url_name not in {
            "home", "learn-hub", "practice-hub", "word-decks", "learning-history",
        }:
            return reverse("home")
    except (Resolver404, ValueError):
        return reverse("home")
    return target


def _polish_mode_return_to(request):
    target = request.POST.get("return_to", "")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return reverse("home")
    try:
        parts = urlsplit(target)
        allowed = study_mode.POLISH_RETURN_ROUTES | {"home", "learn-hub", "practice-hub", "word-decks", "learning-history"}
        if parts.scheme or parts.netloc or resolve(parts.path).url_name not in allowed:
            return reverse("home")
    except (Resolver404, ValueError):
        return reverse("home")
    return target


@require_browser_user
@require_http_methods(["GET", "POST"])
def onboarding(request: HttpRequest) -> HttpResponse:
    """Give a new learner one short, reversible setup step."""
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token, request.supabase_user.id, fallback_name
    )
    suggested_level = request.GET.get("suggested_level", dashboard.level)
    if suggested_level not in PROFILE_LEVELS:
        suggested_level = dashboard.level
    form = {
        "daily_goal_minutes": request.POST.get("daily_goal_minutes", str(dashboard.daily_goal_minutes)),
        "display_name": request.POST.get("display_name", dashboard.display_name).strip(),
        "level": request.POST.get("level", suggested_level).upper(),
        "daily_goal_lessons": request.POST.get(
            "daily_goal_lessons", str(dashboard.daily_goal_lessons)
        ),
    }
    error = ""
    if request.method == "POST":
        if not form["display_name"] or len(form["display_name"]) > 80:
            error = "Укажи имя длиной до 80 символов."
        elif form["level"] not in PROFILE_LEVELS:
            error = "Выбери уровень от A1 до C2."
        else:
            try:
                daily_goal = int(form["daily_goal_lessons"])
            except (TypeError, ValueError):
                daily_goal = 0
            minute_goal = form["daily_goal_minutes"]
            if "daily_goal_minutes" in request.POST and minute_goal not in {str(value) for value in DAILY_GOAL_MINUTES}:
                error = "Выбери цель 10, 15 или 30 минут."
            elif "daily_goal_minutes" not in request.POST and daily_goal not in (1, 2, 3, 4):
                error = "Выбери дневную цель от одного до четырёх уроков."
            elif save_profile_settings(
                request.supabase_access_token,
                request.supabase_user.id,
                form["display_name"],
                form["level"],
                daily_goal,
                **({"daily_goal_minutes": int(minute_goal)} if "daily_goal_minutes" in request.POST else {}),
            ):
                return redirect(f"{reverse('home')}?welcome=1")
            else:
                error = "Не удалось сохранить настройки. Попробуй ещё раз."
    return render(
        request,
        "onboarding.html",
        {
            "onboarding_form": form,
            "onboarding_levels": PROFILE_LEVELS,
            "daily_goal_minutes_options": DAILY_GOAL_MINUTES,
            "onboarding_error": error,
        },
        status=400 if error else 200,
    )


_COURSE_SETTINGS_LIMITS = {
    "ru": "Дневная цель и напоминания сейчас работают только в польском курсе.",
    "pl": "Cel dzienny i przypomnienia działają obecnie tylko w kursie polskiego.",
    "en": "Daily goals and reminders currently work only in the Polish course.",
}

_ACCOUNT_NAME_UNAVAILABLE = {
    "ru": "Не удалось загрузить имя. Обнови страницу и попробуй ещё раз.",
    "pl": "Nie udało się wczytać imienia. Odśwież stronę i spróbuj ponownie.",
    "en": "Could not load your name. Refresh the page and try again.",
}


def _account_settings_context(request, name):
    language = (get_language() or "ru").split("-", 1)[0]
    return {
        "account_display_name": name,
        "account_name_result": request.GET.get("account_name", "") if request.method == "GET" else "",
        "course_settings_limit": _COURSE_SETTINGS_LIMITS.get(language, _COURSE_SETTINGS_LIMITS["ru"]),
        "account_name_unavailable": _ACCOUNT_NAME_UNAVAILABLE.get(language, _ACCOUNT_NAME_UNAVAILABLE["ru"]),
    }


@require_browser_user
@require_http_methods(["GET", "POST"])
def profile(request: HttpRequest, section: str = "profile") -> HttpResponse:
    web_course = study_mode.active_web_code(request)
    if request.method == "POST" and request.POST.get("form_action") == "account_name":
        name = request.POST.get("display_name", "").strip()
        if not name:
            result = "empty"
        elif len(name) > 80:
            result = "long"
        elif save_profile_display_name(request.supabase_access_token, request.supabase_user.id, name):
            result = "saved"
        else:
            result = "failed"
        target = reverse("profile") if section == "profile" else reverse("system-settings")
        return _no_store(redirect(f"{target}?account_name={result}#settings-account"))
    if section == "profile" and request.method == "GET" and web_course == "pl":
        old_next = _safe_profile_next(request)
        if old_next:
            return _no_store(redirect(f"{reverse('system-settings')}?{urlencode({'next': old_next})}#profile-course-level"))
    security_error = getattr(request, "_security_error", "")
    from polskiflow.package_level import PACKAGE_COURSE_LEVELS, package_course_level, set_package_course_level
    from polskiflow.spanish_level import SPANISH_LEVELS, set_spanish_level_receipt, spanish_level_preference

    is_spanish = web_course == "es"
    is_package = web_course in {"it-pilot", "en"}
    course_level_value = (
        spanish_level_preference(request) if is_spanish
        else package_course_level(request, web_course) if is_package
        else ""
    )
    if web_course != "pl" and request.method == "POST" and not security_error:
        action = request.POST.get("form_action")
        if is_spanish and action == "spanish_level":
            level = request.POST.get("spanish_level")
            if level not in ("", *SPANISH_LEVELS):
                return _no_store(HttpResponse(status=400))
            try:
                update_spanish_level(request.supabase_access_token, level)
            except SupabaseAuthError:
                return _no_store(HttpResponse(status=503))
            response = redirect(reverse("system-settings") + "?spanish_level_saved=1")
            set_spanish_level_receipt(response, request, level)
            return _no_store(response)
        if is_package and action == "package_level":
            level = request.POST.get("spanish_level", "")
            if level not in PACKAGE_COURSE_LEVELS:
                return _no_store(HttpResponse(status=400))
            response = redirect(reverse("system-settings") + "?spanish_level_saved=1")
            set_package_course_level(response, request, web_course, level)
            return _no_store(response)
        if action not in {"profile", "reminders"}:
            return _no_store(HttpResponse(status=409))
    form_action = request.POST.get("form_action") if request.method == "POST" else None
    if web_course == "pl" and form_action == "spanish_level":
        return _no_store(HttpResponse(status=409))
    if section == "settings" and request.method == "POST":
        if form_action == "restore_practice_topics":
            response = redirect("system-settings")
            if not persist_practice_topics(response, request, exclude_remote_work=False):
                return _no_store(redirect(f"{reverse('system-settings')}?practice_sync_error=1#practice-topics-settings"))
            return _no_store(response)
        if form_action == "polish_exam_goal":
            value = request.POST.get("polish_exam_goal")
            if value not in {"on", "off"}:
                return _no_store(HttpResponse(status=400))
            try:
                update_polish_exam_goal(request.supabase_access_token, value == "on")
            except SupabaseAuthError:
                return _no_store(redirect(reverse("system-settings") + "?exam_goal_error=1#exam-preference"))
            return _no_store(redirect(reverse("system-settings") + "#exam-preference"))
        if form_action not in {"profile", "reminders"}:
            return HttpResponseNotAllowed(["GET", "POST"])
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token,
        request.supabase_user.id,
        fallback_name,
    )
    profile_form = {
        "display_name": dashboard.display_name,
        "level": dashboard.level,
        "daily_goal_lessons": dashboard.daily_goal_lessons,
        "daily_goal_minutes": str(dashboard.daily_goal_minutes),
    }
    profile_message = ""
    profile_error = ""
    excluded_topics = excluded_practice_topics(request)
    practice_sync_available = request._practice_preferences is not None
    practice_topics_error = (
        "Не удалось сохранить темы практики. Попробуй ещё раз."
        if request.GET.get("practice_sync_error") == "1" else ""
    )
    show_settings = section == "settings" or (request.method == "POST" and not security_error)
    reminder_preferences = (load_reminder_preferences(
        request.supabase_access_token,
        request.supabase_user.id,
    ) if show_settings else None)
    reminder_available = reminder_preferences is not None
    if reminder_preferences is None:
        reminder_preferences = {
            "daily_reminder_enabled": False,
            "reminder_time": "19:00",
            "timezone": "Europe/Warsaw",
        }
    reminder_message = ""
    reminder_error = ""
    return_next = _safe_profile_next(request) if show_settings else ""
    if not security_error and request.method == "POST" and form_action == "reminders":
        reminder_time = request.POST.get("reminder_time", "")
        try:
            datetime.strptime(reminder_time, "%H:%M")
        except ValueError:
            reminder_error = "Укажите корректное время напоминания"
        else:
            reminder_preferences = {
                "daily_reminder_enabled": request.POST.get("daily_reminder_enabled") == "on",
                "reminder_time": reminder_time,
                "timezone": "Europe/Warsaw",
            }
            if save_reminder_preferences(
                request.supabase_access_token,
                request.supabase_user.id,
                reminder_preferences["daily_reminder_enabled"],
                reminder_preferences["reminder_time"],
                reminder_preferences["timezone"],
            ):
                reminder_message = "Настройки напоминаний сохранены"
                reminder_available = True
            else:
                reminder_error = "Не удалось сохранить настройки напоминаний. Попробуйте ещё раз."
    elif not security_error and request.method == "POST" and (form_action == "profile" or section == "profile"):
        profile_form = {
            "display_name": request.POST.get("display_name", dashboard.display_name).strip(),
            "level": request.POST.get("level", dashboard.level).upper(),
            "daily_goal_lessons": request.POST.get("daily_goal_lessons", str(dashboard.daily_goal_lessons)),
            "daily_goal_minutes": request.POST.get("daily_goal_minutes", str(dashboard.daily_goal_minutes)),
        }
        if "display_name" in request.POST and not profile_form["display_name"]:
            profile_error = "Укажите имя"
        elif "display_name" in request.POST and len(profile_form["display_name"]) > 80:
            profile_error = "Имя должно быть не длиннее 80 символов"
        elif profile_form["level"] not in PROFILE_LEVELS:
            profile_error = "Выберите уровень от A1 до C2"
        elif "daily_goal_minutes" in request.POST and profile_form["daily_goal_minutes"] not in {str(value) for value in DAILY_GOAL_MINUTES}:
            profile_error = "Выбери цель 10, 15 или 30 минут."
        elif not profile_form["daily_goal_lessons"].isdigit() or not 1 <= int(profile_form["daily_goal_lessons"]) <= 10:
            profile_error = "Цель должна быть от 1 до 10 уроков в день"
        elif save_profile_settings(
            request.supabase_access_token,
            request.supabase_user.id,
            profile_form["display_name"] if "display_name" in request.POST else None,
            profile_form["level"],
            int(profile_form["daily_goal_lessons"]),
            **({"daily_goal_minutes": int(profile_form["daily_goal_minutes"])} if "daily_goal_minutes" in request.POST else {}),
        ):
            dashboard = replace(
                dashboard,
                display_name=profile_form["display_name"],
                level=profile_form["level"],
                daily_goal_lessons=legacy_lessons_from_minutes(int(profile_form["daily_goal_minutes"])) if "daily_goal_minutes" in request.POST else int(profile_form["daily_goal_lessons"]),
                daily_goal_minutes=int(profile_form["daily_goal_minutes"]) if "daily_goal_minutes" in request.POST else minutes_from_legacy_lessons(int(profile_form["daily_goal_lessons"])),
            )
            profile_message = "Профиль сохранён"
            if request.POST.get('practice_topics_present') == '1':
                if practice_sync_available and save_practice_preferences(
                    request.supabase_access_token, request.supabase_user.id,
                    request.POST.get('exclude_remote_work') == 'on',
                ):
                    practice_sync_available = True
                else:
                    profile_message = ''
                    profile_error = 'Профиль сохранён, но темы практики не синхронизированы. Попробуй ещё раз.'
        else:
            profile_error = "Не удалось сохранить профиль. Попробуйте ещё раз."
    if profile_message and not profile_error and return_next:
        response = _no_store(redirect(return_next))
        if request.POST.get("practice_topics_present") == "1":
            set_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on")
        return _no_store(response)
    response = render(
        request,
        "settings.html" if show_settings else "profile.html",
        {
            "dashboard": dashboard,
            "email": request.supabase_user.email or "Email не указан",
            "profile_display_name": dashboard.display_name,
            "profile_email": request.supabase_user.email,
            "profile_course_level": dashboard.level,
            "profile_levels": PROFILE_LEVELS,
            "daily_goal_minutes_options": DAILY_GOAL_MINUTES,
            "profile_form": profile_form,
            "return_next": return_next,
            "exclude_remote_work": request.POST.get("exclude_remote_work") == "on" if request.method == "POST" and request.POST.get("practice_topics_present") == "1" and request.POST.get("form_action") != "reminders" else "remote-work" in excluded_topics,
            "practice_sync_available": practice_sync_available,
            "profile_message": profile_message,
            "profile_error": profile_error,
            "security_error": security_error,
            "practice_topics_error": practice_topics_error,
            **_account_settings_context(request, dashboard.display_name if dashboard.available else None),
            "settings_course_level": profile_form["level"] if web_course == "pl" else course_level_value,
            "polish_exam_goal": request.supabase_user.polish_exam_goal,
            "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
            "reminder_preferences": reminder_preferences,
            "reminder_available": reminder_available,
            "reminder_message": reminder_message,
            "reminder_error": reminder_error,
            "interface_language_override": request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME),
        },
    )
    if profile_message and request.POST.get("practice_topics_present") == "1":
        set_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on")
    return _no_store(response)


def sources(request: HttpRequest) -> HttpResponse:
    """Show the public attribution and content-source policy summary."""
    return render(request, "sources.html")


def privacy(request: HttpRequest) -> HttpResponse:
    """Show a public, factual inventory of current data handling."""
    from polskiflow.ai_writing import writing_ai_available

    # Language and account controls both depend on cookies, including for guests.
    response = _no_store(render(request, "privacy.html", {"writing_ai_available": writing_ai_available()}))
    patch_vary_headers(response, ["Cookie"])
    return response


@require_browser_user
def profile_data_export(request: HttpRequest) -> HttpResponse:
    """Download an owner-scoped, token-free learning-data snapshot."""
    export = load_privacy_export(
        request.supabase_access_token, request.supabase_user.id, include_legacy_reviews=True,
    )
    if not export.available:
        response = JsonResponse({"error": gettext("Данные временно недоступны. Попробуйте экспорт позже.")}, status=503)
    else:
        response = JsonResponse({
            "schema_version": "2.3",
            "exported_at": timezone.now().isoformat(),
            "account": {"email": request.supabase_user.email},
            **export.datasets,
        }, json_dumps_params={"ensure_ascii": False, "indent": 2})
        response["Content-Disposition"] = 'attachment; filename="lingoflow-data.json"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _build_daily_plan_result(request: HttpRequest, catalog, dashboard, personal_words):
    try:
        plan_minutes = int(request.GET.get("minutes", "15"))
    except (TypeError, ValueError):
        plan_minutes = 15
    if plan_minutes not in DAILY_TIME_MODES:
        plan_minutes = 15
    effective_minutes = plan_minutes if "minutes" in request.GET else dashboard.daily_goal_minutes
    lesson_tasks = build_daily_plan(
        catalog,
        level=dashboard.level,
        completed_all_time=dashboard.all_completed_lesson_ids,
        completed_today=dashboard.completed_lesson_ids,
        personal_words=personal_words,
        today=timezone.localdate(),
        daily_task_limit=dashboard.daily_goal_lessons,
        recent_completion_results=dashboard.recent_completion_results,
        time_budget_minutes=effective_minutes,
    )
    completed_count = sum(task["completed"] for task in lesson_tasks)
    progress_percent = daily_plan_progress(lesson_tasks)["progress_percent"]
    due_words = count_due_words(personal_words, timezone.localdate()) if personal_words is not None else None
    return dashboard, lesson_tasks, completed_count, progress_percent, effective_minutes, due_words


def _daily_plan(request: HttpRequest, catalog):
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, personal_words = parallel_reads(
        partial(load_dashboard_progress, token, owner, fallback_name),
        partial(load_personal_words, token, owner),
    )
    return _build_daily_plan_result(request, catalog, dashboard, personal_words)


def _no_store(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "private, no-store"
    return response


def _auth_rate_limit_response(request, context, template, retry_after):
    context["error"] = "Слишком много попыток. Подождите и попробуйте снова."
    response = render(request, template, context, status=429)
    response["Retry-After"] = str(retry_after)
    return _no_store(response)


def _safe_next(request: HttpRequest) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or "/"
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return "/"


def _safe_profile_next(request: HttpRequest) -> str:
    candidate = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if not candidate or not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return ""
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return ""
