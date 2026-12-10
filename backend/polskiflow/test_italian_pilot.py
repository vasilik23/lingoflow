from datetime import date
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.italian_pilot import italian_pilot_course
from polskiflow.package_courses import registered_package
from polskiflow.study_review_store import StudyRow

_OWNER = "10000000-0000-4000-8000-000000000001"
_OTHER = "20000000-0000-4000-8000-000000000002"


@override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, STUDY_LANGUAGE_SWITCH_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OWNER_ID=_OWNER,
                   ITALIAN_PILOT_OPEN_TO_LEARNERS=False,
                   SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="test-fixture")
class ItalianPilotTests(TestCase):
    def setUp(self):
        super().setUp()
        self.owner = SupabaseUser(_OWNER, "owner@example.test", study_language="es")
        self.other = SupabaseUser(_OTHER, "other@example.test", study_language="es")
        self.token_users = {"owner": self.owner, "other": self.other}
        self.rows = {}
        self.reject_save = False
        self.saved = []
        self._mock("polskiflow.auth.authenticate_access_token", side_effect=self.token_users.get)
        self._mock("polskiflow.package_course_views.load_study_rows", side_effect=self.load)
        self._mock("polskiflow.package_course_views.finish_study_lesson", side_effect=self.finish)
        self._mock("polskiflow.package_course_views._mutation_rate_limit", return_value=None)

    def _mock(self, name, **kwargs):
        p = patch(name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def load(self, token, owner, course):
        self.assertEqual((token, owner, course), ("owner", _OWNER, "it-pilot"))
        return dict(self.rows)

    def finish(self, token, owner, course, lesson, day):
        self.assertEqual((token, owner, course), ("owner", _OWNER, "it-pilot"))
        self.saved.append(lesson)
        if self.reject_save:
            return None
        return self.rows.setdefault(lesson, StudyRow(lesson_id=lesson, completed_on=day))

    def browser(self, token):
        browser = Client(enforce_csrf_checks=True)
        browser.cookies[ACCESS_COOKIE] = token
        browser.cookies["django_language"] = "ru"
        return browser

    def test_owner_only_and_not_registered_for_course_switch_or_native_api(self):
        home = reverse("italian-pilot-home")
        lesson = reverse("italian-pilot-activity", args=["cafe"])
        guest = self.client.get(home)
        self.assertEqual(guest.status_code, 302)
        self.assertIn("/login/", guest["Location"])
        visitor = self.browser("other")
        self.assertEqual(visitor.get(home).status_code, 404)
        self.assertEqual(visitor.get(lesson).status_code, 404)
        self.assertEqual(visitor.get(lesson.replace("cafe", "not-a-lesson")).status_code, 404)
        self.assertIsNone(registered_package("it-pilot"))
        owner = self.browser("owner")
        chooser = owner.get(reverse("study-language-preferences"))
        self.assertNotContains(chooser, 'value="it-pilot"')
        self.assertEqual(owner.get("/learn/courses/it-pilot/cafe/").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/courses/it-pilot/activities/cafe/", headers={
            "Authorization": "Bearer owner",
        }).status_code, 404)
        self.assertEqual(self.saved, [])

    def test_profile_entry_is_owner_only_and_keeps_active_course(self):
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            owner_page = self.browser("owner").get(reverse("profile"))
            self.assertContains(owner_page, reverse("italian-pilot-home"))
            self.assertContains(owner_page, "Итальянский A1")
            other_page = self.browser("other").get(reverse("profile"))
            self.assertNotContains(other_page, reverse("italian-pilot-home"))
        self.assertEqual(self.owner.study_language, "es")

    def test_flag_failure_and_revocation_fail_closed(self):
        home = reverse("italian-pilot-home")
        owner = self.browser("owner")
        for value in ("", "not-a-uuid", _OTHER):
            with self.subTest(value=value), self.settings(ITALIAN_PILOT_OWNER_ID=value):
                self.assertEqual(owner.get(home).status_code, 404)
        with self.settings(STUDY_ACCOUNT_SYNC_ENABLED=False):
            self.assertEqual(owner.get(home).status_code, 404)

    def test_regular_pilot_roundtrip_and_retry_uses_the_dedicated_routes(self):
        owner = self.browser("owner")
        home = reverse("italian-pilot-home")
        first = reverse("italian-pilot-activity", args=["cafe"])
        second = reverse("italian-pilot-activity", args=["reading-menu"])
        landing = owner.get(home)
        self.assertEqual(landing["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("no-store", landing["Cache-Control"])
        self.assertContains(landing, "Готово: 0 / 6")
        self.assertContains(landing, f'href="{first}"')
        self.assertEqual(owner.post(first, {"selected_index": 0}).status_code, 403)
        self.assertEqual(owner.get(first).status_code, 200)
        csrf = owner.cookies["csrftoken"].value
        posted = owner.post(first, {"csrfmiddlewaretoken": csrf, "selected_index": 0})
        self.assertContains(posted, f'data-next-course-lesson href="{second}"')
        self.assertContains(owner.get(home), "Готово: 1 / 6")
        self.reject_save = True
        payload = {"csrfmiddlewaretoken": csrf, "answer": "UN TE\u0300"}
        retry = owner.post(second, payload)
        self.assertContains(retry, 'value="UN TE\u0300"', status_code=503)
        self.assertNotContains(retry, "data-next-course-lesson", status_code=503)
        self.assertNotIn("reading-menu", self.rows)
        self.reject_save = False
        self.assertEqual(owner.post(second, payload).status_code, 200)
        self.assertContains(owner.get(home), "Готово: 2 / 6")
        self.assertEqual(self.rows["reading-menu"].due_on, None)
        self.assertEqual(self.owner.study_language, "es")

    def test_completed_pilot_links_back_to_pilot_not_the_active_language(self):
        owner = self.browser("owner")
        for lesson in italian_pilot_course().activities:
            self.rows[lesson] = StudyRow(lesson, completed_on=date(2026, 12, 10))
        home = reverse("italian-pilot-home")
        self.assertContains(owner.get(home), "Готово: 6 / 6")
        self.assertNotContains(owner.get(home), "data-study-today-primary")
        last = reverse("italian-pilot-activity", args=["cafe-phrase"])
        owner.get(last)
        response = owner.post(last, {"token_order": [1, 2, 0],
                                     "csrfmiddlewaretoken": owner.cookies["csrftoken"].value})
        self.assertContains(response, f'href="{home}"')
        self.assertNotContains(response, "data-next-course-lesson")

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OWNER_ID="")
    def test_open_web_pilot_shows_profile_entry_and_keeps_account_progress_separate(self):
        home = reverse("italian-pilot-home")
        lesson = reverse("italian-pilot-activity", args=["cafe"])
        other_rows = {}

        def load(token, owner, course):
            self.assertEqual(course, "it-pilot")
            self.assertEqual(owner, self.token_users[token].id)
            return self.rows if token == "owner" else other_rows

        def finish(token, owner, course, lesson, day):
            self.assertEqual((token, owner, course), ("other", _OTHER, "it-pilot"))
            return other_rows.setdefault(lesson, StudyRow(lesson_id=lesson, completed_on=day))

        with (patch("polskiflow.package_course_views.load_study_rows", side_effect=load),
              patch("polskiflow.package_course_views.finish_study_lesson", side_effect=finish),
              patch("polskiflow.spanish_pilot.spanish_study_state", return_value={})):
            guest = self.client.get(home)
            self.assertEqual(guest.status_code, 302)
            self.assertIn("/login/", guest["Location"])
            other = self.browser("other")
            self.assertContains(other.get(reverse("profile")), f'href="{home}"')
            self.assertNotContains(other.get(reverse("study-language-preferences")), 'value="it-pilot"')
            landing = other.get(home)
            self.assertContains(landing, "Ранний доступ")
            self.assertNotContains(landing, "Закрытый пилот")
            self.assertContains(landing, "Готово: 0 / 6")
            self.assertEqual(landing["X-Robots-Tag"], "noindex, nofollow")
            self.assertEqual(other.post(lesson, {"selected_index": 0}).status_code, 403)
            csrf = other.cookies["csrftoken"].value
            self.assertContains(other.post(lesson, {"selected_index": 0, "csrfmiddlewaretoken": csrf}),
                                "data-next-course-lesson")
            self.assertContains(other.get(home), "Готово: 1 / 6")
            self.assertContains(self.browser("owner").get(home), "Готово: 0 / 6")
            self.assertEqual(self.other.study_language, "es")
            self.assertIsNone(registered_package("it-pilot"))
            with self.settings(STUDY_ACCOUNT_SYNC_ENABLED=False):
                self.assertEqual(other.get(home).status_code, 404)
            with self.settings(STUDY_LANGUAGE_SWITCH_ENABLED=False):
                self.assertEqual(other.get(home).status_code, 404)
