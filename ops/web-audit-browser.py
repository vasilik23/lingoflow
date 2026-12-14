"""Loopback-only signed web smoke and performance sample with disposable synthetic data."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import gzip
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from urllib.parse import urlsplit
from wsgiref.simple_server import WSGIRequestHandler, make_server

ROOT = Path(__file__).resolve().parents[1]
COURSES = ("pl", "es", "it-pilot")
OWNER = "33333333-aaaa-4444-bbbb-222222222222"


class QuietRequestHandler(WSGIRequestHandler):
    def log_message(self, *_):
        pass


def run(args, scratch):
    # No inherited DB, auth or analytics configuration is used.
    os.environ.update(
        DJANGO_SETTINGS_MODULE="polskiflow.settings", DJANGO_DEBUG="true",
        SUPABASE_URL="", SUPABASE_ANON_KEY="", ACCOUNT_ACTIVITY_ENABLED="false",
        DJANGO_SECURE_SSL_REDIRECT="false", BETA_METRICS_ENABLED="false",
        LEARNING_FUNNEL_ENABLED="false",
    )
    os.environ.pop("DATABASE_URL", None)
    sys.path.insert(0, str(ROOT / "backend"))
    import django
    from django.conf import settings
    from django.contrib.staticfiles.handlers import StaticFilesHandler
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.http import HttpResponse
    from django.test import override_settings
    from django.urls import reverse
    from playwright.sync_api import sync_playwright
    from polskiflow.auth import ACCESS_COOKIE, SupabaseSession, SupabaseUser
    from polskiflow.italian_pilot import select_italian_web
    from polskiflow.progress_store import CompletionSaveResult, DashboardProgress

    settings.DATABASES["default"]["NAME"] = Path(scratch) / "fixture.sqlite3"
    django.setup()
    call_command("migrate", interactive=False, verbosity=0)
    from polskiflow.learning.models import Question

    def fake_user(token):
        if token not in COURSES:
            return None
        return SupabaseUser(OWNER, "test@example.test", "es" if token == "it-pilot" else token)

    from polskiflow.study_review_store import StudyRow

    it_rows = {}
    es_rows = {}
    pl_completions = set()

    def dashboard(token, owner, _email):
        assert owner == OWNER
        completed = frozenset(pl_completions) if token == "pl" else frozenset()
        return DashboardProgress("Test", "A1", 0, completed, True, all_completed_lesson_ids=completed)

    def complete_polish(token, owner, activity, total, score):
        assert (token, owner) == ("pl", OWNER) and 0 <= score <= total
        pl_completions.add(activity)
        return CompletionSaveResult(saved=True, retryable=False)

    def complete_spanish(token, owner, course, activity, day):
        assert (token, owner, course) == ("es", OWNER, "es")
        return es_rows.setdefault(activity, StudyRow(lesson_id=activity, completed_on=day))

    def load_spanish(token, owner, course):
        assert (token, owner, course) == ("es", OWNER, "es")
        return dict(es_rows)

    def local_completion(token, owner, course, activity, day):
        assert (token, owner, course) == ("it-pilot", OWNER, "it-pilot")
        return it_rows.setdefault(activity, StudyRow(lesson_id=activity, completed_on=day))

    sample_mistake = Question.objects.filter(lesson_id="bio-reading-check", is_active=True).order_by("position").first()
    assert sample_mistake is not None
    fake_mistakes = [{"lesson_id": sample_mistake.lesson_id, "question_position": sample_mistake.position}]
    flags = override_settings(
        ALLOWED_HOSTS=["127.0.0.1"], AUTH_COOKIE_SECURE=False, SECURE_SSL_REDIRECT=False,
        STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True,
        SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
    )
    with ExitStack() as setup:
        for fixture in (
            flags,
            patch("polskiflow.auth.authenticate_access_token", side_effect=fake_user),
            patch("polskiflow.auth_views.load_dashboard_progress", side_effect=dashboard),
            patch("polskiflow.lesson_views.save_lesson_completion_result", side_effect=complete_polish),
            patch("polskiflow.spanish_pilot._store_key", side_effect=lambda request:
                  ("es", OWNER, "es") if request.supabase_access_token == "es" else None),
            patch("polskiflow.study_review_store.load_study_rows", side_effect=load_spanish),
            patch("polskiflow.study_review_store.finish_study_lesson", side_effect=complete_spanish),
            patch("polskiflow.auth_views.load_personal_words", return_value=[]),
            patch("polskiflow.auth_views.load_mistakes", return_value=[]),
            patch("polskiflow.mistake_views.load_mistakes", return_value=fake_mistakes),
            patch("polskiflow.mistake_views.set_mistake", return_value=True),
            patch("polskiflow.package_course_views._rows", side_effect=lambda *unused: dict(it_rows)),
            patch("polskiflow.italian_review_views.load_study_rows", side_effect=lambda *unused: dict(it_rows)),
            patch("polskiflow.package_course_views.finish_study_lesson", side_effect=local_completion),
        ):
            setup.enter_context(fixture)
        server = make_server("127.0.0.1", 0, StaticFilesHandler(get_wsgi_application()),
                             handler_class=QuietRequestHandler)
        port = server.server_port
        origin = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        static = ROOT / "backend/polskiflow/learning/static/polskiflow"
        assets = {}
        for file in ("app.css", "i18n-runtime-en.js"):
            data = (static / file).read_bytes()
            assets[file] = {"raw_bytes": len(data), "local_gzip_bytes": len(gzip.compress(data, mtime=0))}
        report = {"kind": "synthetic-browser", "field_metrics": False,
                  "backend_cold_start_measured": False, "viewport": [390, 844],
                  "interface_language": args.locale, "assets": assets,
                  "runs_per_screen": args.runs, "screens": [], "offline": {}}
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=args.chromium,
                                             args=["--no-sandbox", "--disable-dev-shm-usage"])
                routes = {
                    "pl": (
                        reverse("course"),
                        reverse("lesson", args=["bio-reading-check"]),
                        'main a[href^="/lesson/"]:visible',
                    ),
                    "es": (
                        reverse("learn-hub"),
                        reverse("spanish-cafe-pilot"),
                        'main a[href^="/pilot/es/"]:visible',
                    ),
                    "it-pilot": (
                        reverse("learn-hub"),
                        reverse("italian-pilot-activity", args=["cafe"]),
                        'main a[href^="/learn/italian-pilot/"]:visible',
                    ),
                }
                pilot = HttpResponse()
                select_italian_web(pilot, fake_user("it-pilot"))

                def context(course, *, width=390, theme="dark", locale=args.locale):
                    ctx = browser.new_context(viewport={"width": width, "height": 844},
                                              service_workers="block", color_scheme=theme)
                    ctx.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith(origin + "/")
                              else route.abort())
                    cookies = [{"name": ACCESS_COOKIE, "value": course, "url": origin},
                               {"name": "django_language", "value": locale, "url": origin}]
                    if course == "it-pilot":
                        cookies.extend({"name": cookie.key, "value": cookie.value, "url": origin}
                                       for cookie in pilot.cookies.values())
                    ctx.add_cookies(cookies)
                    return ctx

                def guest_context(locale, width, theme):
                    ctx = browser.new_context(viewport={"width": width, "height": 844},
                                              service_workers="block", color_scheme=theme)
                    ctx.route("**/*", lambda route: route.continue_()
                              if route.request.url.startswith(origin + "/") else route.abort())
                    ctx.add_cookies([{"name": "django_language", "value": locale, "url": origin}])
                    return ctx

                def fill_auth(page, email):
                    page.locator("#email").fill(email)
                    page.locator("#password").fill("SamplePassword875")

                def confirm_and_sign_in(page, confirmation_url, email, session):
                    # Only use the route/query generated by the fake provider call.
                    # Never visit an external URL or process a real confirmation token.
                    parsed = urlsplit(confirmation_url)
                    assert parsed.path == reverse("login")
                    page.goto(origin + parsed.path + "?" + parsed.query)
                    fill_auth(page, email)
                    with patch("polskiflow.auth_views.sign_in", return_value=session):
                        with page.expect_navigation() as response:
                            page.locator(".auth-entry-form button[type=submit]").click()
                        assert response.value.status == 200

                def finish_polish_lesson(page, activity):
                    from polskiflow.content import grammar, quiz, task

                    def submit(action, button="button"):
                        form = page.locator('#lesson-flow form').filter(
                            has=page.locator(f'input[name=action][value="{action}"]'))
                        with page.expect_response(lambda r: r.request.method == "POST"
                                                  and r.url == origin + reverse("lesson-step", args=[activity])) as posted:
                            form.locator(button).click()
                        assert posted.value.status == 200

                    kind = task(activity)["kind"]
                    if kind in {"words", "review"}:
                        from polskiflow.lesson_views import _lesson_flashcards
                        for _ in _lesson_flashcards(activity, kind):
                            submit("reveal")
                            submit("know")
                    else:
                        questions = quiz(activity)
                        if kind == "grammar":
                            questions = grammar(activity)["questions"]
                            submit("start")
                        for question in questions:
                            submit("answer", f'button[name=choice][value="{question["correct"]}"]')
                            submit("next")

                from polskiflow.public_demo_store import load_demo_lesson
                from polskiflow.spanish_lessons import BY_ID, CAFE

                report["polish_spanish_first_session"] = []
                for course in ("pl", "es"):
                    for locale, width, theme, confirmation in (("ru", 320, "dark", False), ("en", 390, "light", True)):
                        ctx = guest_context(locale, width, theme)
                        try:
                            page = ctx.new_page()
                            page.goto(origin + "/")
                            page.locator(f".entry-course-{course} a").click()
                            if course == "pl":
                                page.locator("a[href*='step=exercise']").click()
                                correct = load_demo_lesson("A1")["question"]["correct"]
                            else:
                                correct = CAFE.correct_answers[0]
                            page.locator(f'.public-demo-form input[name=answer][value="{correct}"]').check()
                            with page.expect_navigation() as demo_feedback:
                                page.locator(".public-demo-form button[type=submit]").click()
                            assert demo_feedback.value.status == 200 and not pl_completions and not es_rows
                            assert page.locator("[data-trial-first-week]").is_visible()
                            page.locator('main a[href^="/register/"][href*="next="]').click()
                            assert page.locator("#study-language").input_value() == course
                            email = f"synthetic-{course}-{locale}@example.test"
                            fake_session = SupabaseSession(course, "fixture", 3600, fake_user(course))
                            fill_auth(page, email)
                            with patch("polskiflow.auth_views.sign_up",
                                       return_value=None if confirmation else fake_session) as signup:
                                with page.expect_navigation() as registered:
                                    page.locator(".auth-entry-form button[type=submit]").click()
                                assert registered.value.status == 200
                                assert signup.call_args.kwargs["study_language"] == course
                                confirmation_url = signup.call_args.kwargs["email_redirect_to"]
                            if confirmation:
                                assert urlsplit(page.url).path == reverse("register")
                                confirm_and_sign_in(page, confirmation_url, email, fake_session)
                            first = urlsplit(page.url).path
                            if course == "pl":
                                assert first.startswith("/lesson/"), first
                                activity = first.strip("/").split("/")[-1]
                                finish_polish_lesson(page, activity)
                                assert pl_completions == {activity}
                                result = page.locator(".lesson-result-status")
                                result.wait_for()
                                assert result.inner_text() in {"Результат сохранён.", "Result saved."}
                                assert page.locator("main a.complete-next").first.is_visible()
                            else:
                                assert first == reverse(CAFE.route)
                                page.locator("#cafe-draft").fill("Un café, por favor.")
                                with page.expect_navigation() as finished:
                                    page.locator("button[name=action][value=finish]").click()
                                assert finished.value.status == 200 and set(es_rows) == {"cafe"}
                                assert page.locator("[data-spanish-followup]").get_attribute("href") == reverse(BY_ID["introductions"].route)
                        finally:
                            ctx.close()

                        # A fresh browser has no signed lesson-progress cookies.
                        # Login again and verify Today uses the saved account result.
                        ctx = guest_context(locale, width, theme)
                        try:
                            page = ctx.new_page()
                            page.goto(origin + reverse("login"))
                            fill_auth(page, email)
                            with patch("polskiflow.auth_views.sign_in", return_value=fake_session):
                                with page.expect_navigation() as logged_in:
                                    page.locator(".auth-entry-form button[type=submit]").click()
                                assert logged_in.value.status == 200
                            assert urlsplit(page.url).path == reverse("home")
                            if course == "pl":
                                assert page.locator('progress[aria-labelledby="today-level-progress-label"]').get_attribute("value") == "1"
                                assert page.locator("[data-study-today-primary]").get_attribute("href") != first
                            else:
                                assert page.locator("[data-study-today-primary]").get_attribute("href") == reverse(BY_ID["introductions"].route)
                            report["polish_spanish_first_session"].append({
                                "course": course, "locale": locale, "width": width, "theme": theme,
                                "confirmation": confirmation, "first_receipt": True, "fresh_browser": True,
                            })
                        finally:
                            ctx.close()
                            pl_completions.clear()
                            es_rows.clear()

                report["italian_first_session"] = []
                for locale, width, theme, confirmation in (("ru", 320, "dark", False), ("en", 390, "light", True)):
                    ctx = guest_context(locale, width, theme)
                    it_rows.clear()
                    try:
                        page = ctx.new_page()
                        page.goto(origin + "/")
                        page.locator(".entry-course-it a").click()
                        page.wait_for_url(origin + reverse("italian-guest-demo"))
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                        answer = page.locator('input[name="answer"][value="coffee"]')
                        assert answer.locator("..").bounding_box()["height"] >= 44
                        answer.check()
                        with page.expect_navigation() as demo_feedback:
                            page.locator(".public-demo-form button[type=submit]").click()
                        assert demo_feedback.value.status == 200 and not it_rows
                        page.locator('.lesson-footer-actions a[href^="/register/"]').click()
                        assert page.locator("#study-language").input_value() == "it-pilot"
                        demo_link = page.locator("[data-study-demo-italian]")
                        assert demo_link.get_attribute("href") == reverse("italian-guest-demo")
                        email = f"synthetic-{locale}@example.test"
                        fill_auth(page, email)
                        fake_session = SupabaseSession("it-pilot", "fixture", 3600, fake_user("it-pilot"))
                        with patch("polskiflow.auth_views.sign_up",
                                   return_value=None if confirmation else fake_session) as signup:
                            page.locator(".auth-entry-form button[type=submit]").click()
                            assert signup.call_args.kwargs["study_language"] == "pl"
                            confirmation_url = signup.call_args.kwargs["email_redirect_to"]
                        if confirmation:
                            confirm_and_sign_in(page, confirmation_url, email, fake_session)
                        page.wait_for_url(origin + "/")
                        first = reverse("italian-pilot-activity", args=["cafe"])
                        second = reverse("italian-pilot-activity", args=["reading-menu"])
                        page.locator(f'[data-study-today-primary][href="{first}"]').click()
                        page.locator('main input[name="selected_index"][value="0"]').check()
                        with page.expect_navigation() as saved:
                            page.locator("main form button[type=submit].primary-button").click()
                        assert saved.value.status == 200 and "cafe" in it_rows
                        assert page.locator("[data-next-course-lesson]").get_attribute("href") == second
                        page.goto(origin + "/")
                        assert page.locator("[data-study-today-primary]").get_attribute("href") == second
                    finally:
                        ctx.close()

                    ctx = guest_context(locale, width, theme)
                    try:
                        page = ctx.new_page()
                        page.goto(origin + reverse("italian-guest-demo"))
                        page.locator('main a[href^="/login/"][href*="next="]').click()
                        page.locator('a[href^="/forgot-password/"]').click()
                        page.locator("#email").fill(email)
                        with patch("polskiflow.auth_views.request_password_reset") as request_reset:
                            page.locator("main form button[type=submit]").click()
                            reset = urlsplit(request_reset.call_args.args[1])
                            assert reset.path == reverse("reset-password") and not reset.query
                        page.goto(origin + reset.path + "#type=recovery&access_token=synthetic-fixture")
                        assert not urlsplit(page.url).fragment
                        page.locator("#password").fill("UpdatedPassword875")
                        page.locator("#password-confirmation").fill("UpdatedPassword875")
                        with patch("polskiflow.auth_views.update_password") as update:
                            page.locator("[data-recovery-submit]").click()
                            update.assert_called_once_with("synthetic-fixture", "UpdatedPassword875")
                        assert urlsplit(page.url).path == reverse("login")
                        assert "password_reset=1" in urlsplit(page.url).query
                        assert not any(cookie["name"] == "web_recovery_return" for cookie in ctx.cookies())
                        fill_auth(page, email)
                        with patch("polskiflow.auth_views.sign_in", return_value=fake_session):
                            page.locator(".auth-entry-form button[type=submit]").click()
                        page.wait_for_url(origin + "/")
                        assert page.locator("[data-study-today-primary]").get_attribute("href") == second
                        report["italian_first_session"].append({
                            "locale": locale, "width": width, "theme": theme, "confirmation": confirmation,
                            "first_receipt": True, "correct_next": True, "fresh_browser_recovery": True,
                        })
                    finally:
                        ctx.close()
                        it_rows.clear()

                if args.first_session_only:
                    browser.close()
                    return report

                for course, (learn, lesson, learn_action) in routes.items():
                    for screen, route, selector, expect in (
                        ("today", reverse("home"),
                         'main a:is([data-study-today-primary], [href^="/lesson/"], [href^="/course/"]):visible',
                         "navigate"),
                        ("learn", learn, learn_action, "navigate"),
                        ("lesson", lesson,
                         '#lesson-flow button[name="choice"]:visible' if course == "pl" else 'main input[type="radio"]:visible',
                         "answer" if course == "pl" else "checked"),
                    ):
                        rows = []
                        for _ in range(args.runs):
                            ctx = context(course)
                            try:
                                page = ctx.new_page()
                                began = time.perf_counter()
                                response = page.goto(origin + route, wait_until="domcontentloaded")
                                assert response and response.status == 200 and "/login" not in page.url, (course, screen)
                                action = page.locator(selector).first
                                assert action.count() == 1, (course, screen, "no visible action")
                                action.wait_for(state="visible", timeout=7000)
                                ready = time.perf_counter()
                                nav = page.evaluate("""() => {
                                  const n = performance.getEntriesByType('navigation')[0];
                                  return {response_ms: Math.round(n.responseStart),
                                    loaded_bytes: Math.round(n.encodedBodySize +
                                      performance.getEntriesByType('resource').reduce((n,r) => n + r.encodedBodySize, 0))};
                                }""")
                                if expect == "navigate":
                                    dest = action.evaluate("(a) => a.href")
                                    assert dest.startswith(origin + "/") and dest != page.url
                                    action.click()
                                    page.wait_for_url(dest, timeout=7000)
                                elif expect == "answer":
                                    with page.expect_response(lambda r: r.request.method == "POST", timeout=7000) as posted:
                                        action.click()
                                    assert posted.value.status == 200
                                else:
                                    action.check()
                                    assert action.is_checked()
                                rows.append({"usable_ms": round((ready - began) * 1000),
                                             "action_ms": round((time.perf_counter() - ready) * 1000), **nav})
                            finally:
                                ctx.close()
                        report["screens"].append({"course": course, "screen": screen,
                            "median": {k: round(statistics.median(r[k] for r in rows)) for k in rows[0]}})
                ctx = context("es")
                try:
                    page = ctx.new_page()
                    page.goto(origin + routes["es"][1] + "?phase=write")
                    draft = page.locator("[data-spanish-draft]")
                    draft.fill("Un vaso de agua, por favor.")
                    ctx.set_offline(True)
                    page.locator("[data-spanish-finish-form] button[value=finish]").click()
                    assert page.locator("[data-spanish-finish-notice]").is_visible()
                    notice = page.locator("[data-spanish-finish-notice]")
                    assert notice.inner_text() == page.locator("[data-spanish-finish-form]").get_attribute("data-offline-notice")
                    assert page.url.endswith("?phase=write")
                    assert draft.input_value() == "Un vaso de agua, por favor."
                    ctx.set_offline(False)
                    page.locator("[data-spanish-finish-notice]").wait_for(state="hidden", timeout=7000)
                    page.locator("[data-spanish-finish-form] button[value=finish]").click()
                    page.wait_for_url("**?phase=done*", timeout=7000)
                    report["offline"]["spanish_write"] = "draft retained offline; normal retry made after reconnecting"
                    page.goto(origin + routes["es"][1] + "?phase=start")
                    audio = page.locator("[data-spanish-audio]").first
                    normal = audio.locator('[data-spanish-rate="1"]')
                    slow = audio.locator('[data-spanish-rate="0.72"]')
                    assert normal.get_attribute("data-spanish-src") != slow.get_attribute("data-spanish-src")
                    blocked = origin + normal.get_attribute("data-spanish-src")
                    page.route(blocked, lambda route: route.abort())
                    normal.click()
                    status = audio.locator("[data-spanish-audio-status]")
                    status.get_by_text(audio.get_attribute("data-unavailable"), exact=True).wait_for(timeout=7000)
                    assert normal.get_attribute("aria-pressed") == "false"
                    assert slow.is_enabled()
                    report["offline"]["spanish_audio"] = "unavailable recording reports failure and leaves other speed available"
                finally:
                    ctx.close()
                report["polish_placement"] = []
                for width, locale, theme, scale in (
                    (320, "ru", "dark", 200), (390, "pl", "light", 100), (1440, "en", "dark", 100),
                ):
                    ctx = context("pl", width=width, theme=theme, locale=locale)
                    try:
                        if scale != 100:
                            ctx.route("**/placement.css?*", lambda route: route.fulfill(
                                response=route.fetch(),
                                body=(static / "placement.css").read_text() + "\nhtml { font-size: 200% !important; }",
                            ))
                        page = ctx.new_page()
                        url = origin + reverse("placement-check")
                        page.goto(url)
                        assert page.evaluate("document.activeElement === document.body")
                        assert page.evaluate("getComputedStyle(document.documentElement).fontSize") == f"{16 * scale / 100:g}px"
                        page.keyboard.press("Tab")
                        skip = page.locator(".skip-link")
                        assert skip.evaluate("e => e === document.activeElement && e.getBoundingClientRect().right <= innerWidth")
                        for n in range(4):
                            form = page.locator("form.placement-card")
                            submit = form.locator('button[type="submit"]')
                            if n == 0:
                                submit.press("Enter")
                                assert form.locator("fieldset input").first.evaluate(
                                    "e => !e.validity.valid && e === document.activeElement")
                            for radio in form.locator('input[value="-1"]').all():
                                radio.check()
                            with page.expect_navigation() as posted:
                                submit.press("Enter")
                            assert posted.value.status == 200
                            target = "#placement-progress-label" if n < 3 else "#placement-result"
                            page.wait_for_function("(s) => document.activeElement?.matches(s)", arg=target, timeout=3000)
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                            assert page.locator('.placement-flow a[href="/welcome/"]').count() == 1
                            page.keyboard.press("Tab")
                            if n < 3:
                                assert page.locator('input[name="answer_0"]').first.evaluate(
                                    "e => e === document.activeElement")
                            else:
                                assert page.locator('a[href*="?suggested_level="]').evaluate(
                                    "e => e === document.activeElement")
                                details = page.locator(".placement-disclosure").first
                                details.locator("summary").press("Enter")
                                assert details.get_attribute("open") is not None
                                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                        page.goto(url)
                        page.locator("form.placement-card input[name=state]").evaluate("e => e.value = ''")
                        form = page.locator("form.placement-card")
                        for radio in form.locator('input[value="-1"]').all():
                            radio.check()
                        with page.expect_navigation() as posted:
                            form.locator('button[type="submit"]').press("Enter")
                        assert posted.value.status == 400
                        page.wait_for_function("() => document.activeElement?.matches('.placement-flow [role=alert]')", timeout=3000)
                        assert page.locator('progress').get_attribute("value") == "1"
                        report["polish_placement"].append({"width": width, "locale": locale,
                            "theme": theme, "text_percent": scale, "focus": "steps, result, error",
                            "manually_select_level_links": 1})
                    finally:
                        ctx.close()
                report["additional_accessibility"] = []
                for width, scale, locale, theme in ((320, 200, "ru", "dark"), (390, 100, "en", "light")):
                    for course, name in (
                        ("es", "spanish-reading-library"), ("es", "spanish-diagnostic"),
                        ("it-pilot", "practice-hub"), ("pl", "account-security"),
                    ):
                        ctx = context(course, width=width, theme=theme, locale=locale)
                        try:
                            if scale == 200:
                                ctx.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
                                  const style = document.createElement('style');
                                  style.textContent = 'html {font-size: 200% !important}';
                                  document.head.append(style);
                                }, {once: true})""")
                            page = ctx.new_page()
                            path = reverse(name)
                            response = page.goto(origin + path)
                            assert response.status == 200 and page.url == origin + path, name

                            def fits():
                                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), name

                            fits()
                            if name == "spanish-reading-library":
                                page.locator("[data-spanish-reading-card] h2 a").first.click()
                                form = page.locator(".spanish-reading-form")
                                for fieldset in form.locator("fieldset").all():
                                    fieldset.locator("input").first.check()
                                with page.expect_navigation() as posted:
                                    form.locator('button[type="submit"]').press("Enter")
                                assert posted.value.status == 200
                                page.wait_for_function(
                                    "() => document.activeElement?.matches('[data-reading-score]')")
                                fits()
                                assert page.locator("[data-reading-mistake]").count() > 0
                                page.locator("[data-reading-retry]").press("Enter")
                                form.wait_for(state="visible")
                                fits()
                            if name == "spanish-diagnostic":
                                form = page.locator(".spanish-diagnostic-form")
                                for fieldset in form.locator("fieldset").all()[:2]:
                                    fieldset.locator("input").first.check()
                                form.evaluate("e => e.noValidate = true")
                                with page.expect_navigation() as posted:
                                    form.locator('button[type="submit"]').press("Enter")
                                assert posted.value.status == 200 and form.locator("input:checked").count() == 2
                                page.wait_for_function(
                                    "() => document.activeElement?.matches('.spanish-diagnostic-error [role=alert]')")
                                page.keyboard.press("Tab")
                                jump = page.locator(".spanish-diagnostic-error a")
                                assert jump.evaluate("e => e === document.activeElement")
                                target = jump.get_attribute("href")
                                jump.press("Enter")
                                page.wait_for_function("(s) => document.activeElement?.matches(s)", arg=target)
                                fits()
                                for fieldset in form.locator("fieldset").all():
                                    if not fieldset.locator("input:checked").count():
                                        fieldset.locator("input").first.check()
                                with page.expect_navigation() as posted:
                                    form.locator('button[type="submit"]').press("Enter")
                                assert posted.value.status == 200
                                page.wait_for_function(
                                    "() => document.activeElement?.id === 'spanish-diagnostic-result-title'")
                                fits()
                            if name == "practice-hub":
                                topics = page.locator("main [data-package-topic]")
                                assert topics.count() == 27
                                page.locator("main [data-package-category=food] > summary").press("Enter")
                                topic = topics.locator('xpath=self::details[@data-package-topic="cafe"]')
                                topic.locator("summary").press("Enter")
                                exercise = topic.locator('a[href*="/cafe-listening/"]')
                                exercise_path = exercise.get_attribute("href")
                                exercise.press("Enter")
                                page.wait_for_url(origin + exercise_path)
                                assert page.locator("[data-package-audio] audio").count() == 2
                                assert page.locator("main form button[type=submit].primary-button").is_visible()
                                fits()
                            if name == "account-security":
                                assert page.locator("main button.danger-button").count() == 0
                                with page.expect_navigation() as opened:
                                    page.locator("main a.danger-soft").press("Enter")
                                assert opened.value.status == 200 and page.url == origin + reverse("account-delete")
                                assert page.locator("main button.danger-button").count() == 1
                                assert page.locator("main input[name=current_password]").get_attribute("required") is not None
                                fits()
                                page.locator(f'main a[href="{path}"]').press("Enter")
                                page.wait_for_url(origin + path)
                            report["additional_accessibility"].append({
                                "screen": name, "width": width, "text_percent": scale, "locale": locale,
                                "theme": theme, "verified": True,
                            })
                        finally:
                            ctx.close()
                report["practice_outcome_focus"] = []
                for course, locale, theme in (("pl", "ru", "dark"), ("it-pilot", "pl", "light")):
                    ctx = context(course, width=320, theme=theme, locale=locale)
                    try:
                        page = ctx.new_page()
                        if course == "pl":
                            page.goto(origin + reverse("mistake-practice") + "?from=practice")
                            wrong = (sample_mistake.correct + 1) % len(sample_mistake.options)
                            for correct, choice in ((False, wrong), (True, sample_mistake.correct)):
                                with page.expect_navigation() as posted:
                                    page.locator(f'form.options button[value="{choice}"]').press("Enter")
                                assert posted.value.status == 200
                                state = "correct" if correct else "wrong"
                                verdict = page.locator(f".mistake-result.{state}")
                                verdict.wait_for()
                                page.wait_for_function(
                                    "(s) => document.activeElement?.matches(s)", arg=f".mistake-result.{state}")
                                assert verdict.inner_text().strip()
                                assert verdict.evaluate("e => e.nextElementSibling.matches('.feedback')")
                                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                                page.keyboard.press("Tab")
                                next_action = page.locator("main a.compact-button")
                                assert next_action.evaluate("e => e === document.activeElement")
                                with page.expect_navigation() as next_page:
                                    page.keyboard.press("Enter")
                                assert next_page.value.status == 200
                        else:
                            page.goto(origin + reverse("italian-pilot-activity", args=["cafe-listening"]))
                            for answer, status, target in (
                                ("zzz", 200, "[data-course-result]"), ("   ", 400, "#package-answer-error"),
                            ):
                                entry = page.locator("main input[name=answer]")
                                entry.fill(answer)
                                with page.expect_navigation() as posted:
                                    page.locator("main form button[type=submit].primary-button").press("Enter")
                                assert posted.value.status == status
                                page.wait_for_function("(s) => document.activeElement?.matches(s)", arg=target)
                                page.keyboard.press("Tab")
                                assert entry.evaluate("e => e === document.activeElement")
                                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                        report["practice_outcome_focus"].append({"course": course, "locale": locale,
                            "theme": theme, "width": 320, "verdict_focused": True})
                    finally:
                        ctx.close()
                report["italian_course_navigation"] = []
                for locale, width, theme in (("ru", 320, "dark"), ("en", 390, "light")):
                    it_rows.clear()
                    ctx = context("it-pilot", width=width, theme=theme, locale=locale)
                    try:
                        page = ctx.new_page()
                        library = reverse("italian-pilot-reading")
                        page.goto(origin + reverse("learn-hub"))
                        tabs = page.locator('[data-course-learn-tabs="it-pilot"]')
                        assert tabs.locator('[data-course-tab="course"]').get_attribute("aria-current") == "page"
                        assert page.locator("[data-package-category]").count() == 5
                        assert page.locator("[data-package-category][open]").count() == 0
                        food = page.locator("[data-package-category=food] > summary")
                        assert food.inner_text() == {"ru": "Еда и покупки", "en": "Food and shopping"}[locale]
                        assert not page.locator("#package-topic-cafe summary").is_visible()
                        food.press("Enter")
                        assert page.locator("#package-topic-cafe summary").is_visible()
                        food.press("Space")
                        assert not page.locator("#package-topic-cafe summary").is_visible()
                        tabs.locator('[data-course-tab="reading"]').click()
                        assert page.url == origin + library
                        assert tabs.locator('[data-course-tab="reading"]').get_attribute("aria-current") == "page"
                        assert page.locator("a[data-package-topic]").count() == 27
                        page.locator("[data-package-category=food] > summary").click()
                        page.locator('a#package-topic-cafe[href*="reading-menu"]').click()
                        assert "origin=library" in page.url
                        page.locator('main input[name="answer"]').fill("un tè")
                        with page.expect_navigation() as stored:
                            page.locator("main form button[type=submit].primary-button").click()
                        assert stored.value.status == 200 and "reading-menu" in it_rows
                        page.locator(f'main a.primary-button[href="{library}"]').click()
                        assert page.url == origin + library
                        page.add_style_tag(content="html { font-size: 200% !important; }")
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                        page.goto(origin + reverse("practice-hub") + "?topic=cafe#package-topic-cafe")
                        assert page.locator("[data-package-category][open]").count() == 1
                        assert page.locator("[data-package-category=food][open] #package-topic-cafe[open]").is_visible()
                        page.locator('#package-topic-cafe a[href*="cafe-listening"]').click()
                        assert page.url.endswith("?practice_topic=cafe")
                        page.locator('main input[name="answer"]').fill("caffè")
                        with page.expect_navigation() as stored:
                            page.locator("main form button[type=submit].primary-button").click()
                        assert stored.value.status == 200 and "cafe-listening" in it_rows
                        next_url = page.locator("main [data-next-course-lesson]").get_attribute("href")
                        assert next_url == reverse("italian-pilot-activity", args=["cafe-phrase"]) + "?practice_topic=cafe"
                        audio_durations = {}
                        for topic, listening, answer, phrase in (
                            ("clothes-shop", "clothes-listening", "blu", "clothes-try-on"),
                            ("restaurant", "restaurant-listening", "acqua", "restaurant-bill"),
                            ("pharmacy", "pharmacy-listening", "cerotti", "pharmacy-phrase"),
                            ("post-office", "post-office-listening", "indirizzo", "post-office-phrase"),
                            ("appointment", "appointment-listening", "martedì", "appointment-phrase"),
                            ("museum", "museum-listening", "sette", "museum-phrase"),
                            ("home-repair", "home-repair-listening", "luce", "home-repair-phrase"),
                            ("meeting-friends", "meeting-friends-listening", "cinema", "meeting-friends-phrase"),
                            ("city-bus", "city-bus-listening", "fermata", "city-bus-phrase"),
                            ("work-message", "work-message-listening", "pranzo", "work-message-phrase"),
                            ("supermarket", "supermarket-listening", "corsia", "supermarket-phrase"),
                            ("weekend-weather", "weekend-weather-listening", "sole", "weekend-weather-phrase"),
                            ("airport", "airport-listening", "12", "airport-phrase"),
                            ("italian-class", "italian-class-listening", "venti", "italian-class-phrase"),
                            ("laundromat", "laundromat-listening", "30", "laundromat-phrase"),
                            ("family", "family-listening", "19", "family-phrase"),
                            ("library", "library-listening", "venerdì", "library-phrase"),
                            ("lost-found", "lost-found-listening", "nera", "lost-found-phrase"),
                            ("wifi", "wifi-listening", "ospiti", "wifi-phrase"),
                        ):
                            page.goto(origin + reverse("practice-hub") + f"?topic={topic}")
                            page.locator(f'#package-topic-{topic} a[href*="{listening}"]').click()
                            durations = []
                            for speed in ("normal", "slow"):
                                audio = page.locator(f'audio[aria-labelledby="package-audio-{speed}"]')
                                src = audio.get_attribute("src")
                                assert src == f"/static/polskiflow/audio/italian/a1/{topic}-{speed}.mp3"
                                audio.evaluate("e => { e.preload = 'metadata'; e.load() }")
                                page.wait_for_function(
                                    "(label) => Number.isFinite(document.querySelector('audio[aria-labelledby=' + label + ']').duration)",
                                    arg="package-audio-" + speed,
                                )
                                durations.append(audio.evaluate("e => e.duration"))
                            assert durations[0] > 1 and durations[1] > durations[0]
                            page.locator('main input[name="answer"]').fill(answer)
                            with page.expect_navigation() as stored:
                                page.locator("main form button[type=submit].primary-button").click()
                            assert stored.value.status == 200 and listening in it_rows
                            assert page.locator("main [data-next-course-lesson]").get_attribute("href") == (
                                reverse("italian-pilot-activity", args=[phrase]) + f"?practice_topic={topic}"
                            )
                            audio_durations[topic] = durations
                        report["italian_course_navigation"].append({"locale": locale, "width": width,
                            "theme": theme, "library_roundtrip": True, "same_topic_practice": True,
                            "keyboard_topic_categories": True,
                            "topic_audio_durations": audio_durations})
                    finally:
                        ctx.close()
                        it_rows.clear()
                report["word_feedback"] = []
                for course, locale, theme in (
                    ("pl", "ru", "dark"), ("es", "pl", "light"), ("it-pilot", "en", "dark"),
                ):
                    ctx = context(course, theme=theme, locale=locale)
                    try:
                        page = ctx.new_page()
                        path = reverse("word-listen", args=[course, "a1", "food"])
                        for correct in (True, False):
                            page.goto(origin + path)
                            answers = page.locator('.word-listen-choices button')
                            assert answers.count() == 4
                            assert page.locator("main [data-scroll-feedback]").count() == 0
                            button = answers.locator('xpath=self::button[@value="1"]' if correct
                                                     else 'xpath=self::button[@value!="1"]').first
                            button.focus()
                            button.press("Enter")
                            verdict = page.locator('.word-listen-feedback h3[data-scroll-feedback]')
                            page.wait_for_function(
                                "() => document.activeElement?.matches('.word-listen-feedback h3[data-scroll-feedback]')"
                            )
                            assert verdict.inner_text().strip()
                            page.add_style_tag(content="html { font-size: 200% !important; }")
                            assert page.evaluate("""() => {
                                const card = document.querySelector('.word-deck-card');
                                const button = card.querySelector('[data-deck-next]');
                                const a = card.getBoundingClientRect(), b = button.getBoundingClientRect();
                                return a.left >= 0 && a.right <= innerWidth + 1 &&
                                    card.scrollWidth <= card.clientWidth + 1 &&
                                    b.left >= a.left && b.right <= a.right &&
                                    button.scrollWidth <= button.clientWidth + 1;
                            }"""), (course, locale, correct)
                            page.keyboard.press("Tab")
                            assert page.locator('[data-deck-next]').evaluate("e => e === document.activeElement")
                            report["word_feedback"].append({"course": course, "locale": locale,
                                "theme": theme, "correct": correct, "text_percent": 200,
                                "verdict_focused": True, "next_is_first_tab": True})
                    finally:
                        ctx.close()
                ctx = context("es", locale="ru")
                try:
                    page = ctx.new_page()
                    path = reverse("word-listen", args=["es", "a1", "food"]) + "?mode=write"
                    for answer, target in (
                        ("вода", ".word-listen-feedback h3"),
                        ("другое слово", ".word-listen-feedback h3"),
                        (" ", "#word-translation-error"),
                    ):
                        page.goto(origin + path)
                        field = page.locator("#word-translation")
                        assert not field.evaluate("e => e === document.activeElement")
                        field.fill(answer)
                        field.press("Enter")
                        page.wait_for_function(
                            "selector => document.activeElement?.matches(selector)", arg=target
                        )
                        assert page.locator(target).inner_text().strip()
                        if target == "#word-translation-error":
                            assert field.get_attribute("aria-invalid") == "true"
                            page.keyboard.press("Shift+Tab")
                            assert field.evaluate("e => e === document.activeElement")
                        else:
                            page.keyboard.press("Tab")
                            assert page.locator("[data-deck-next]").evaluate("e => e === document.activeElement")
                    report["word_writing"] = "keyboard focus reaches result or validation error and continues predictably"
                finally:
                    ctx.close()
                if args.axe:
                    report["layout"] = []
                    for course, locale, width, theme in (
                        ("pl", "ru", 320, "dark"), ("es", "pl", 390, "light"), ("it-pilot", "en", 1440, "dark"),
                        ("pl", "en", 390, "light"), ("es", "ru", 320, "dark"), ("it-pilot", "pl", 390, "light"),
                    ):
                        ctx = context(course, width=width, theme=theme, locale=locale)
                        try:
                            page = ctx.new_page()
                            for route in ("home", "learn-hub", "practice-hub", "profile", "learning-history",
                                          "system-settings", "help-center", "global-search", "account-security",
                                          "study-language-preferences", "word-decks"):
                                response = page.goto(origin + reverse(route), wait_until="domcontentloaded")
                                assert response and response.status == 200 and "/login" not in page.url, (course, route)
                                assert page.locator("main").count() == 1
                                assert page.locator(".app-nav .nav-link").count() == 3
                                assert page.locator(".app-user-menu [data-user-menu-profile]").count() == 1
                                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (course, route, width)
                                if route == "home":
                                    assert page.locator("[data-today-course-header]").count() == 1
                                    action = page.locator("[data-study-today-primary]")
                                    assert action.count() == 1 and action.get_attribute("href").startswith("/")
                                if route == "profile":
                                    assert page.locator("[data-account-profile-header]").count() == 1
                                if route == "learning-history":
                                    assert page.locator("main h1").count() == 1
                                    assert page.locator("main .account-navigation [aria-current=page]").count() == 1
                                if route == "learn-hub":
                                    nav = page.locator("[data-course-learn-tabs]")
                                    assert nav.locator('[data-course-tab="course"][aria-current="page"]').count() == 1
                                    assert page.locator("[data-shared-course-resume]").count() <= 1
                                    nav.locator('[data-course-tab="reading"]').click()
                                    nav.locator('[data-course-tab="reading"][aria-current="page"]').wait_for(state="visible")
                                    assert page.locator("main h1").count() == 1
                                    page.add_style_tag(content="html { font-size: 200% !important; }")
                                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (course, route, width, 200)
                                    nav.locator('[data-course-tab="course"]').click()
                                    nav.locator('[data-course-tab="course"][aria-current="page"]').wait_for(state="visible")
                                if route == "practice-hub":
                                    nav = page.locator("[data-course-practice-nav]")
                                    expected = ["skills", "words", "reviews"] + (["exam"] if course == "pl" else [])
                                    assert nav.locator("a").evaluate_all("(links) => links.map(a => a.dataset.practiceTab)") == expected
                                    page.add_style_tag(content="html { font-size: 200% !important; }")
                                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (course, route, width, 200)
                                    assert all(a.bounding_box()["height"] >= 44 for a in nav.locator("a").all())
                                    nav.locator('[data-practice-tab="words"]').click()
                                    page.locator('[data-practice-tab="words"][aria-current="page"]').wait_for(state="visible")
                                    page.locator('[data-practice-tab="reviews"]').click()
                                    page.locator('[data-practice-tab="reviews"][aria-current="page"]').wait_for(state="visible")
                                    page.locator('[data-practice-tab="skills"]').click()
                                    page.locator('[data-practice-tab="skills"][aria-current="page"]').wait_for(state="visible")
                                report["layout"].append({"course": course, "locale": locale,
                                    "width": width, "theme": theme, "route": route, "root_overflow": False})
                        finally:
                            ctx.close()
                    report["accessibility"] = []
                    for locale, width, theme, scale in (
                        ("ru", 320, "dark", 100), ("pl", 390, "light", 100),
                        ("en", 1440, "light", 100), ("en", 720, "dark", 200),
                    ):
                        ctx = context("es", width=width, theme=theme, locale=locale)
                        try:
                            page = ctx.new_page()
                            page.goto(origin + reverse("spanish-reading-library"))
                            if scale == 200:
                                page.add_style_tag(content="html { font-size: 200% !important; }")
                            cards = page.locator("[data-spanish-reading-card]")
                            assert cards.count() >= 10
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                            for card in cards.all():
                                title = card.locator("h2").inner_text()
                                assert card.get_by_role("link", name=title, exact=True).count() == 1
                            page.add_script_tag(path=args.axe)
                            result = page.evaluate("() => axe.run({runOnly: ['label-content-name-mismatch']})")
                            targets = [part for violation in result["violations"]
                                       for node in violation["nodes"] for part in node["target"]]
                            assert not targets, targets
                            first = cards.first
                            link = first.locator("h2 a")
                            link.focus()
                            assert link.evaluate("e => e.matches(':focus-visible')")
                            assert link.evaluate("e => getComputedStyle(e, '::after').outlineStyle") == "solid"
                            dest = link.get_attribute("href")
                            first.scroll_into_view_if_needed()
                            box = first.bounding_box()
                            page.mouse.click(box["x"] + box["width"] - 8, box["y"] + box["height"] / 2)
                            page.wait_for_url(origin + dest, timeout=7000)
                            if locale == "en":
                                page.goto(origin + reverse("help-center"))
                                assert page.get_by_text("My reports", exact=True).count() == 1
                            report["accessibility"].append({"locale": locale, "width": width,
                                "theme": theme, "text_percent": scale, "rule": "label-content-name-mismatch",
                                "match": True, "keyboard_outline": True, "card_hit_area": True})
                        finally:
                            ctx.close()
                browser.close()
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True, help="Local Chromium executable; no connection URL")
    parser.add_argument("--runs", metavar="N", type=int, default=3, choices=range(1, 7))
    parser.add_argument("--locale", choices=("ru", "pl", "en"), default="ru")
    parser.add_argument("--axe", help="Local axe.min.js for the optional name/role acceptance matrix")
    parser.add_argument("--check-budget", action="store_true", help="Check loose local regression guards, not field performance")
    parser.add_argument("--first-session-only", action="store_true", help="Run the guest-to-first-completion fixtures only")
    args = parser.parse_args()
    if args.first_session_only and args.check_budget:
        parser.error("--first-session-only cannot be combined with --check-budget")
    with tempfile.TemporaryDirectory(prefix="lingoflow-web-audit-") as directory:
        report = run(args, directory)
    if args.check_budget:
        limits = {"usable_ms": 1000, "action_ms": 750, "loaded_bytes": 550_000}
        exceeded = [[screen["course"], screen["screen"], metric]
                    for screen in report["screens"] for metric, ceiling in limits.items()
                    if screen["median"][metric] > ceiling]
        if report["assets"]["app.css"]["local_gzip_bytes"] > 40_000:
            exceeded.append(["asset", "app.css", "local_gzip_bytes"])
        if report["assets"]["i18n-runtime-en.js"]["local_gzip_bytes"] > 55_000:
            exceeded.append(["asset", "i18n-runtime-en.js", "local_gzip_bytes"])
        report["local_budget_exceeded"] = exceeded
    print(json.dumps(report, ensure_ascii=False))
    if report.get("local_budget_exceeded"):
        sys.exit(1)
