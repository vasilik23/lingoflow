from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import (
    ACCESS_COOKIE, REFRESH_COOKIE, SupabaseAuthError, SupabaseSession, SupabaseUser,
    sign_up, update_study_language,
)

PL_USER = SupabaseUser("owner", "learner@example.test")
ES_USER = SupabaseUser("owner", "learner@example.test", "es")


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
)
class StudyModeTests(TestCase):
    def setUp(self):
        self.selector = reverse("study-language-preferences")
        self.authenticate = patch("polskiflow.auth.authenticate_access_token")
        self.user_from_token = self.authenticate.start()
        self.user_from_token.return_value = PL_USER
        self.addCleanup(self.authenticate.stop)

    def signed_in(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture"

    def test_grouped_toolbar_exposes_search_for_both_courses(self):
        self.signed_in()
        for user in (PL_USER, ES_USER):
            with self.subTest(course=user.study_language):
                self.user_from_token.return_value = user
                response = self.client.get(reverse("practice-hub"))
                self.assertContains(response, 'class="toolbar-actions"', count=1)
                self.assertContains(response, 'class="user-menu app-user-menu"', count=1)
                self.assertContains(response, 'class="mobile-search-shortcut"', count=1)

    def test_spanish_practice_keeps_the_same_default_with_reviews(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        state = {
            "due_lessons": [], "upcoming_lessons": [{"title": "Scheduled"}],
            "phrases_to_save": [], "unavailable": False,
        }
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value=state):
            self.assertEqual(self.client.get("/practice/").context["practice_view"], "exercises")
            self.assertEqual(self.client.get("/practice/?view=unknown").context["practice_view"], "exercises")
            self.assertEqual(self.client.get("/practice/?view=reviews").context["practice_view"], "reviews")

    @override_settings(AUTH_COOKIE_SECURE=True)
    def test_spanish_practice_remembers_only_an_explicit_tab_click(self):
        from polskiflow.study_mode import SPANISH_PRACTICE_TAB_COOKIE

        self.signed_in()
        self.user_from_token.return_value = ES_USER
        practice = reverse("practice-hub")
        cookie = SPANISH_PRACTICE_TAB_COOKIE

        deep_link = self.client.get(practice, {"view": "reviews"}, secure=True)
        self.assertEqual(deep_link.context["practice_view"], "reviews")
        self.assertNotIn(cookie, deep_link.cookies)
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "exercises")

        choice = self.client.get(practice, {
            "view": "reviews", "remember_tab": "1", "catalog_level": "A2",
        }, secure=True)
        self.assertRedirects(choice, practice + "?view=reviews&catalog_level=A2",
                             fetch_redirect_response=False)
        self.assertEqual(choice.cookies[cookie]["path"], practice)
        self.assertTrue(choice.cookies[cookie]["secure"])
        self.assertTrue(choice.cookies[cookie]["httponly"])
        self.assertEqual(choice.cookies[cookie]["samesite"], "Lax")
        self.assertIn("no-store", choice.headers["Cache-Control"])

        # Links from lessons/drills and browser reloads never change the tab selection.
        drills = self.client.get(practice, {"view": "exercises"}, secure=True)
        self.assertEqual(drills.context["practice_view"], "exercises")
        self.assertNotIn(cookie, drills.cookies)
        legacy = self.client.get(practice, {"interactive": "listening"}, secure=True)
        self.assertEqual(legacy.context["practice_view"], "exercises")
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "reviews")
        head = self.client.head(practice, {"view": "exercises", "remember_tab": "1"}, secure=True)
        self.assertNotIn(cookie, head.cookies)
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "reviews")

        self.user_from_token.return_value = SupabaseUser("other-owner", "other@example.test", "es")
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "exercises")
        self.user_from_token.return_value = PL_USER
        polish = self.client.get(practice, {"view": "exercises", "remember_tab": "1"}, secure=True)
        self.assertNotIn(cookie, polish.cookies)
        self.user_from_token.return_value = ES_USER
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "reviews")

        self.client.get(practice, {"view": "exercises", "remember_tab": "1"}, secure=True)
        self.assertEqual(self.client.get(practice, secure=True).context["practice_view"], "exercises")

    def test_spanish_today_explains_the_recommendation_without_duplicate_action(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        url = "/practice/es/interactive/cafe/phrase-builder/"
        state = {
            "next_lesson": None, "due_lessons": [], "unavailable": False,
            "next_interactive": {"url": url, "icon": "target", "cta": "Тренировать"},
            "adaptive_recommendation": {
                "url": url, "kind": "interactive", "badge": "Рекомендация",
                "reason": "Потренируй тему ещё раз", "cta": "Открыть упражнение",
            },
        }
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value=state):
            page = self.client.get("/")
            self.assertContains(page, f'href="{url}"', count=1)
            self.assertContains(page, "Потренируй тему ещё раз", count=1)
            self.assertNotContains(page, 'class="adaptive-plan-banner"')
            state["adaptive_recommendation"]["url"] = "/learn/es/reading/"
            distinct = self.client.get("/")
            self.assertContains(distinct, 'class="adaptive-plan-banner"', count=1)
            self.assertContains(distinct, f'href="{url}"', count=1)

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True, STUDY_ACCOUNT_SYNC_ENABLED=True)
    def test_profile_shares_account_name_without_sharing_unsupported_course_controls(self):
        from polskiflow.italian_pilot import ITALIAN_PILOT_ID
        from polskiflow.progress_store import DashboardProgress

        self.signed_in()
        owner = "0bdb8562-2f96-4bd0-9e83-a6cbde01ac04"
        settings_url = reverse("system-settings")
        profile_url = reverse("profile")
        with (
            patch("polskiflow.auth_views.load_profile_display_name", return_value="Ada"),
            patch("polskiflow.auth_views.load_dashboard_progress", return_value=DashboardProgress(
                "Ada", "B1", 0, frozenset(), True,
            )),
            patch("polskiflow.auth_views.save_profile_display_name", return_value=True) as save_name,
            patch("polskiflow.auth_views.save_profile_settings", return_value=True) as save_course,
        ):
            for course in ("pl", "es", "it"):
                with self.subTest(course=course):
                    self.user_from_token.return_value = SupabaseUser(
                        owner, "learner@example.test", "pl" if course == "pl" else "es",
                    )
                    if course == "it":
                        self.assertEqual(self.client.post(self.selector, {"study_language": ITALIAN_PILOT_ID}).status_code, 302)
                    page = self.client.get(settings_url)
                    self.assertNotContains(page, 'id="settings-account"')
                    self.assertContains(page, 'id="interface-language"')
                    profile = self.client.get(profile_url)
                    self.assertContains(profile, 'id="settings-account"')
                    self.assertContains(profile, 'name="display_name" type="text" value="Ada"', count=1)
                    if course == "pl":
                        self.assertContains(page, 'name="daily_reminder_enabled"')
                        self.assertContains(page, 'name="daily_goal_minutes"')
                    else:
                        self.assertNotContains(page, 'name="daily_reminder_enabled"')
                        self.assertNotContains(page, 'name="daily_goal_minutes"')
                        self.assertContains(page, "Дневная цель и напоминания сейчас работают только в польском курсе.")
                        self.assertContains(profile, "<h2>Ada</h2>")
                        self.assertContains(profile, "data-account-profile-header", count=1)
                    result = self.client.post(profile_url, {
                        "form_action": "account_name", "display_name": " Marta ",
                    })
                    self.assertRedirects(result, profile_url + "?account_name=saved#settings-account",
                                         fetch_redirect_response=False)
                    save_name.assert_called_with("fixture", owner, "Marta")
                    self.assertIn("no-store", result.headers["Cache-Control"])
            self.assertEqual(save_name.call_count, 3)
            save_course.assert_not_called()
            self.user_from_token.return_value = SupabaseUser(owner, "learner@example.test", "pl")
            self.client.cookies.pop("web_italian_pilot", None)
            result = self.client.post(settings_url, {
                "form_action": "profile", "level": "A2", "daily_goal_minutes": "15",
            })
            self.assertEqual(result.status_code, 200)
            save_course.assert_called_once_with("fixture", owner, None, "A2", 4, daily_goal_minutes=15)

    def test_account_name_errors_do_not_report_a_save(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        profile_url = reverse("profile")
        with (
            patch("polskiflow.auth_views.load_profile_display_name", return_value=None),
            patch("polskiflow.auth_views.save_profile_display_name", return_value=False) as save,
        ):
            page = self.client.get(profile_url)
            self.assertContains(page, "Не удалось загрузить имя")
            self.assertContains(page, 'autocomplete="name" required disabled')
            for name, result in (("", "empty"), ("A" * 81, "long"), ("Ada", "failed")):
                page = self.client.post(profile_url, {"form_action": "account_name", "display_name": name})
                self.assertRedirects(page, profile_url + f"?account_name={result}#settings-account",
                                     fetch_redirect_response=False)
            save.assert_called_once_with("fixture", "owner", "Ada")

    def test_registration_persists_language_even_if_email_confirmation_prevents_session(self):
        response = self.client.get(reverse("register"))
        self.assertContains(response, 'name="study_language"')
        self.assertContains(response, 'value="es"')
        with patch("polskiflow.auth_views.sign_up", return_value=None) as register:
            response = self.client.post(reverse("register"), {
                "email": "new-learner@example.test",
                "password": "SamplePassword875",
                "study_language": "es",
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(register.call_args.kwargs["study_language"], "es")
        self.assertIn("next=%2F", register.call_args.kwargs["email_redirect_to"])
        self.assertNotIn("welcome", register.call_args.kwargs["email_redirect_to"])

    def test_switch_updates_account_and_switches_web_surfaces_without_touching_polish(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language") as update:
            def save(token, code):
                self.user_from_token.return_value = ES_USER if code == "es" else PL_USER
            update.side_effect = save
            result = self.client.post(self.selector, {"study_language": "es"}, follow=True)
            update.assert_called_once_with("fixture", "es")
            self.assertEqual(result.context["study_mode"]["selected"]["code"], "es")
            self.assertContains(result, 'href="/history/"')
            self.assertContains(self.client.get(reverse("learn-hub")), reverse("spanish-cafe-pilot"))
            practice = self.client.get(reverse("practice-hub"))
            self.assertContains(practice, 'id="spanish-interactive"')
            self.assertContains(practice, 'class="practice-section-nav"')
            self.assertContains(practice, 'aria-current="page" data-practice-tab="skills"')
            self.assertContains(practice, 'data-word-decks-link', count=1)
            self.assertContains(self.client.get(reverse("word-decks")), 'aria-current="page" data-practice-tab="words"')
            reviews = self.client.get(reverse("practice-hub"), {"view": "reviews"})
            self.assertContains(reviews, 'aria-current="page" data-practice-tab="reviews"')
            self.assertNotContains(practice, 'href="/exam/b1/"')
            protected_link = self.client.get(reverse("course"))
            self.assertContains(protected_link, "Это материал польского курса")
            self.assertContains(protected_link, 'name="return_to" value="/course/"')
            profile = self.client.get(reverse("profile"))
            self.assertContains(profile, "learner@example.test")
            self.assertContains(profile, 'href="/privacy/"')
            self.assertEqual(self.client.post(reverse("profile"), {"level": "A1"}).status_code, 409)

            other_browser = Client()
            other_browser.cookies[ACCESS_COOKIE] = "fixture"
            other_home = other_browser.get(reverse("home"))
            self.assertEqual(other_home.context["study_mode"]["selected"]["code"], "es")
            self.assertEqual(other_home.headers["Content-Language"], "ru")

            result = self.client.post(self.selector, {"study_language": "pl", "return_to": "/course/?level=B1"}, follow=True)
            update.assert_called_with("fixture", "pl")
            self.assertEqual(result.status_code, 200)
            self.assertNotContains(result, "Испанский · A1")
            self.assertEqual(result.redirect_chain, [("/course/?level=B1", 302)])
            self.assertEqual(self.client.get(reverse("course")).status_code, 200)

    def test_successful_save_survives_alternating_fresh_and_stale_auth_metadata(self):
        self.signed_in()
        self.client.cookies["django_language"] = "ru"
        with patch("polskiflow.auth_views.update_study_language") as update:
            response = self.client.post(self.selector, {"study_language": "es"})
        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        update.assert_called_once_with("fixture", "es")

        for snapshot, route, marker in (
            (ES_USER, "home", 'data-es-streak'),
            (PL_USER, "learn-hub", 'href="/learn/es/reading/"'),
            (ES_USER, "practice-hub", 'id="spanish-interactive"'),
            (PL_USER, "spanish-reading-library", 'lang="es"'),
            (PL_USER, "system-settings", 'id="spanish-level-setting"'),
            (PL_USER, "course", "Это материал польского курса"),
        ):
            with self.subTest(route=route):
                self.user_from_token.return_value = snapshot
                page = self.client.get(reverse(route))
                self.assertContains(page, marker)
                self.assertEqual(page.headers["Content-Language"], "ru")

        self.user_from_token.return_value = ES_USER
        with patch("polskiflow.auth_views.update_study_language"):
            self.client.post(self.selector, {"study_language": "pl"})
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")

    def test_saved_course_receipt_is_limited_to_that_browser_session(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language"):
            response = self.client.post(self.selector, {"study_language": "es"})
        name = "lingoflow_study_language_receipt"
        receipt = response.cookies[name]
        self.assertTrue(receipt["httponly"])
        self.assertEqual(receipt["samesite"], "Lax")
        self.assertNotContains(
            self.client.get(reverse("home"), HTTP_AUTHORIZATION="Bearer fixture"), "Испанский · A1",
        )
        api_page = self.client.get(reverse("current-user"))
        self.assertEqual(api_page.wsgi_request.supabase_user.study_language, "pl")

        self.user_from_token.return_value = SupabaseUser("other-owner", "other@example.test")
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")
        self.user_from_token.return_value = PL_USER
        self.client.cookies[ACCESS_COOKIE] = "different-session"
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")

        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.client.cookies[name] = receipt.value + "corrupted"
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")
        self.client.cookies[name] = receipt.value
        with patch("polskiflow.auth_views.sign_out"):
            logout = self.client.post(reverse("logout"))
        self.assertEqual(logout.cookies[name]["max-age"], 0)

    def test_refresh_uses_the_course_from_the_new_session(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language"):
            self.client.post(self.selector, {"study_language": "es"})
        self.client.cookies[REFRESH_COOKIE] = "old-refresh"
        new = SupabaseSession("new-access", "new-refresh", 3600, PL_USER)
        self.user_from_token.return_value = None
        with patch("polskiflow.auth.refresh_session", return_value=new):
            page = self.client.get(reverse("home"))
        self.assertNotContains(page, "Испанский · A1")
        self.assertEqual(page.cookies[ACCESS_COOKIE].value, "new-access")

    def test_switch_fails_closed_for_invalid_value_and_failed_write(self):
        self.signed_in()
        with patch("polskiflow.auth_views.update_study_language", side_effect=SupabaseAuthError("offline")) as update:
            self.assertEqual(self.client.post(self.selector, {"study_language": "it"}).status_code, 400)
            update.assert_not_called()
            self.assertEqual(self.client.post(self.selector, {"study_language": "es"}).status_code, 503)
        self.assertNotContains(self.client.get(reverse("home")), "Испанский · A1")

    def test_spanish_practice_shows_empty_state_with_next_lesson_in_all_locales(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        for language, message in (
            ("ru", "Пока нечего повторять."),
            ("pl", "Nie ma jeszcze powtórek."),
            ("en", "No reviews yet."),
        ):
            with self.subTest(language=language):
                self.client.cookies["django_language"] = language
                response = self.client.get(reverse("practice-hub"), {"view": "reviews"})
                self.assertContains(response, message)
                self.assertContains(response, reverse("spanish-cafe-pilot"))
                self.assertNotContains(response, 'name="answer"')

    def test_spanish_practice_and_today_show_stored_review_as_due(self):
        from datetime import date
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        mock_lesson = {
            "id": "cafe", "title": "Заказать в кафе", "url": reverse("spanish-cafe-pilot"),
            "review_url": reverse("spanish-cafe-pilot") + "?phase=review", "completed": True,
            "due": date(2026, 12, 3), "review_ready": True,
        }
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={
            "lessons": [mock_lesson], "due_lessons": [mock_lesson], "upcoming_lessons": [], "next_lesson": None,
        }):
            self.assertContains(self.client.get(reverse("home")), "Повторить · 1")
            self.assertContains(self.client.get(reverse("practice-hub"), {"view": "reviews"}), "?phase=review")

    def test_spanish_today_explains_primary_action_when_review_and_lesson_are_both_available(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        lesson = {"title": "Следующая тема", "level": "A2", "continue_url": "/learn/es/a2/yesterday/?phase=write",
                  "progress_started": True, "url": "/learn/es/a2/yesterday/"}
        oldest = {"id": "cafe", "review_url": reverse("spanish-cafe-pilot") + "?phase=review"}
        newest = {"id": "other", "review_url": reverse("spanish-vocab-review", kwargs={"lesson_id": "cafe", "index": 1})}
        for due in ([], [oldest, newest]):
            with self.subTest(due=bool(due)), patch("polskiflow.spanish_pilot.spanish_study_state", return_value={
                "due_lessons": due, "next_lesson": lesson,
            }):
                page = self.client.get(reverse("home"))
                self.assertContains(page, 'data-study-today-primary', count=1)
                self.assertContains(page, 'data-study-today-alternative', count=int(bool(due)))
                if due:
                    body = page.content.decode()
                    self.assertLess(body.index('id="study-review-today-title"'), body.index('id="study-next-title"'))
                    self.assertContains(page, f'data-study-today-primary href="{oldest["review_url"]}"')
                    self.assertContains(page, f'data-study-today-alternative href="{lesson["continue_url"]}"')
                    self.assertNotContains(page, f'href="{newest["review_url"]}"')
                else:
                    self.assertContains(page, f'data-study-today-primary href="{lesson["continue_url"]}"')

    def test_spanish_today_keeps_partial_progress_out_of_recommendations(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={
            "unavailable": True,
            "progress_summary": "Пройдено 0 из 13 уроков",
            "next_lesson": {"title": "Урок не следует предлагать", "continue_url": "/learn/es/a1/cafe/"},
            "due_lessons": [{"review_url": "/learn/es/a1/cafe/?phase=review"}],
        }):
            page = self.client.get(reverse("home"))
        self.assertContains(page, "Прогресс пока не загрузился.")
        self.assertContains(page, f'data-study-today-primary href="{reverse("learn-hub")}"')
        self.assertNotContains(page, "Пройдено 0 из 13 уроков")
        self.assertNotContains(page, "Урок не следует предлагать")
        self.assertNotContains(page, "?phase=review")

    def test_old_polish_link_rejects_an_external_return_target(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        for target in ("https://example.test/course/", "//example.test/course/", "/profile/export/"):
            with self.subTest(target=target), patch("polskiflow.auth_views.update_study_language"):
                response = self.client.post(self.selector, {"study_language": "pl", "return_to": target})
                self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)

    def test_signup_has_separate_guest_demo_for_each_available_language(self):
        response = self.client.get(reverse("register"))
        self.assertContains(response, 'data-study-demo-polish="/demo/"')
        self.assertContains(response, 'data-study-demo-spanish="/demo/es/"')
        self.assertContains(self.client.get(reverse("spanish-guest-demo")), "Hola")
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
            self.assertNotContains(self.client.get(reverse("register")), "data-study-demo-spanish")

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False)
    def test_disabled_target_falls_back_to_polish_and_is_not_selectable(self):
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        self.assertEqual(self.client.get(reverse("course")).status_code, 200)
        self.assertNotContains(self.client.get(self.selector), 'value="es"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=False)
    def test_rollout_flag_keeps_the_existing_web_and_registration(self):
        self.assertNotContains(self.client.get(reverse("register")), 'name="study_language"')
        self.signed_in()
        self.user_from_token.return_value = ES_USER
        self.assertEqual(self.client.get(self.selector).status_code, 404)
        self.assertEqual(self.client.get(reverse("course")).status_code, 200)

    def test_auth_contract_for_signup_and_preference_storage(self):
        with patch("polskiflow.auth._auth_request", return_value={}) as request:
            self.assertIsNone(sign_up("learner@example.test", "password", study_language="es"))
            request.assert_called_once_with("/auth/v1/signup", {
                "email": "learner@example.test", "password": "password",
                "data": {"lingoflow_study_language": "es"},
            })
        with patch("polskiflow.auth._auth_request", return_value={
            "user_metadata": {"lingoflow_study_language": "es"}
        }) as request:
            update_study_language("fixture", "es")
            request.assert_called_once_with(
                "/auth/v1/user", {"data": {"lingoflow_study_language": "es"}},
                method="PUT", access_token="fixture",
            )
