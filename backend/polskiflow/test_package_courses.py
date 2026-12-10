from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.lesson_draft_store import LessonDraftLoadResult
from polskiflow.package_courses import PACKAGE_COURSES, load_package_course
from polskiflow.progress_store import DashboardProgress

_FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "isolated-third-course.json"
_PACKAGE = "it-demo"
_CHOICE = {"position": 0, "selected_index": 0}


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_ANON_KEY="anon",
)
class PackageCourseTests(TestCase):
    def setUp(self):
        super().setUp()
        self.preferences = {"a": "pl", "b": _PACKAGE}
        self.study_rows = {
            ("a", "es", "cafe"): self.row("a", "es", "cafe", "2026-12-07"),
        }
        self.writes = []
        self.fail_write = False
        self.browser = Client(enforce_csrf_checks=True)
        self.browser.cookies[ACCESS_COOKIE] = "a"
        self.browser.cookies["django_language"] = "en"
        self.start("polskiflow.auth.authenticate_access_token", side_effect=self.authenticate)
        self.start("polskiflow.auth_views.update_study_language", side_effect=self.set_preference)
        self.start("polskiflow.api_views.update_study_language", side_effect=self.set_preference)
        self.start("polskiflow.api_views.load_dashboard_progress", return_value=DashboardProgress(
            "Learner", "A1", 6, frozenset({"polish-saved"}), True, all_completed_lesson_ids=frozenset({"polish-saved"}),
        ))
        self.start("polskiflow.api_views.load_personal_words", return_value=[])
        self.start("polskiflow.api_views.load_latest_lesson_draft_result", return_value=LessonDraftLoadResult(True))
        self.start("polskiflow.api_views._mutation_rate_limit", return_value=None)
        self.start("polskiflow.package_course_views._mutation_rate_limit", return_value=None)
        self.start("polskiflow.study_review_store._request", side_effect=self.study_request)

    def start(self, target, **kwargs):
        patcher = patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    @staticmethod
    def row(owner, course, activity, completed):
        return {"user_id": owner, "study_language": course, "lesson_id": activity,
                "completed_on": completed, "due_on": None, "last_reviewed_on": None}

    def authenticate(self, token):
        if token not in self.preferences:
            return None
        return SupabaseUser(token, f"{token}@example.test", study_language=self.preferences[token])

    def set_preference(self, token, language):
        self.preferences[token] = language

    def study_request(self, path, token, payload=None):
        if payload is not None:
            self.assertEqual(path, "rpc/apply_study_lesson_action")
            self.assertEqual(payload["p_action"], "finish")
            course, activity = payload["p_study_language"], payload["p_lesson_id"]
            self.writes.append((token, course, activity))
            if self.fail_write:
                return None
            self.study_rows.setdefault((token, course, activity),
                                       self.row(token, course, activity, payload["p_today"]))
            return [self.study_rows[token, course, activity]]
        self.assertEqual(urlsplit(path).path, "study_lesson_state")
        query = parse_qs(urlsplit(path).query)
        self.assertEqual(query["user_id"], [f"eq.{token}"])
        self.assertEqual(len(query["study_language"]), 1)
        course = query["study_language"][0].removeprefix("eq.")
        return [row for (owner, key, _), row in self.study_rows.items() if (owner, key) == (token, course)]

    def package_registry(self):
        course = load_package_course(_FIXTURE)
        return patch.dict(PACKAGE_COURSES, {course.id: course}, clear=True)

    def bootstrap(self, token="a"):
        response = self.client.get("/api/v1/me/bootstrap/?course=active", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.headers["Cache-Control"], "private, no-store")
        return response.json()["data"]

    def endpoint(self, verb, suffix="", token="a", data=None, course=_PACKAGE, activity="cafe"):
        route = f"/api/v1/courses/{course}/activities/{activity}/{suffix}"
        return getattr(self.client, verb)(
            route, **({"data": data, "content_type": "application/json"} if data is not None else {}),
            headers={"Authorization": f"Bearer {token}", "Accept-Language": "en"},
        )

    def select_web(self, lang):
        url = reverse("study-language-preferences")
        self.browser.get(url)
        return self.browser.post(url, {
            "study_language": lang, "csrfmiddlewaretoken": self.browser.cookies["csrftoken"].value,
        })

    def test_package_is_never_available_without_explicit_test_registration(self):
        selector = self.browser.get(reverse("study-language-preferences"))
        self.assertNotContains(selector, _PACKAGE)
        self.assertEqual(self.select_web(_PACKAGE).status_code, 400)
        for verb, route, data in (("get", "", None), ("get", "continuation/", None), ("post", "answer/", _CHOICE)):
            self.assertEqual(self.endpoint(verb, route, data=data).status_code, 404)
        profile = self.client.get("/api/v1/me/profile/", headers={"Authorization": "Bearer a"}).json()["data"]["profile"]
        self.assertNotIn("package_courses", profile)
        self.assertEqual(self.bootstrap("b")["course_id"], "pl")
        self.assertEqual(self.writes, [])

    def test_web_selection_and_completion_visible_via_expo_without_leaking_to_es_pl_or_owner(self):
        with self.package_registry():
            selector = self.browser.get(reverse("study-language-preferences"))
            self.assertContains(selector, _PACKAGE)
            self.assertContains(selector, "Test course")
            self.assertRedirects(self.select_web(_PACKAGE), "/", fetch_redirect_response=False)
            browser_today = self.browser.get("/")
            cafe_page = reverse("package-course-lesson", args=(_PACKAGE, "cafe"))
            goodbye_page = reverse("package-course-lesson", args=(_PACKAGE, "goodbye"))
            self.assertContains(browser_today, f'href="{cafe_page}"')
            self.assertContains(self.browser.get("/learn/"), f'href="{goodbye_page}"')
            self.assertContains(self.browser.get(cafe_page), "How do you greet someone?")
            self.assertEqual(self.browser.post(cafe_page, {"selected_index": 0}).status_code, 403)

            today = self.bootstrap()
            self.assertEqual(today["course_kind"], "package")
            self.assertEqual(today["today"]["tasks"][0]["activity"], {"course_id": _PACKAGE, "activity_id": "cafe"})
            detail = self.endpoint("get").json()["data"]
            self.assertNotIn("correct_index", detail["question"])
            self.assertEqual(detail["question"]["options"], ["Ciao", "Grazie"])
            self.assertEqual(self.endpoint("get", "continuation/").json()["data"]["status"], "incomplete")
            token = self.browser.cookies["csrftoken"].value
            wrong = self.browser.post(cafe_page, {"selected_index": 1, "csrfmiddlewaretoken": token})
            self.assertContains(wrong, "data-course-result")
            self.assertEqual(self.writes, [])
            passed = self.browser.post(cafe_page, {"selected_index": 0, "csrfmiddlewaretoken": token})
            self.assertContains(passed, f'data-next-course-lesson href="{goodbye_page}"')
            self.assertEqual(self.writes, [("a", _PACKAGE, "cafe")])
            self.assertEqual(self.bootstrap()["today"]["tasks"][0]["id"], "goodbye")
            self.assertEqual(self.bootstrap("b")["today"]["tasks"][0]["id"], "cafe")
            self.assertEqual(self.endpoint("get", "continuation/").json()["data"]["next"]["activity_id"], "goodbye")

            self.preferences["a"] = "es"
            es = self.bootstrap()
            self.assertEqual(es["course_id"], "es")
            self.assertEqual(es["progress"]["completed_lesson_count"], 1)
            self.assertEqual(self.study_rows["a", "es", "cafe"]["completed_on"], "2026-12-07")
            self.preferences["a"] = "pl"
            pl = self.bootstrap()
            self.assertEqual(pl["course_id"], "pl")
            self.assertEqual(pl["progress"]["completed_lesson_count"], 1)
            self.preferences["a"] = _PACKAGE
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 1)
            self.assertEqual(self.endpoint("get", course="es", activity="goodbye").status_code, 404)

    def test_profile_registration_write_failure_and_native_replay(self):
        with self.package_registry():
            headers = {"Authorization": "Bearer a", "Accept-Language": "en"}
            response = self.client.patch("/api/v1/me/profile/", {"study_language": _PACKAGE},
                                         content_type="application/json", headers=headers)
            profile = response.json()["data"]["profile"]
            self.assertEqual(response.status_code, 200)
            self.assertIn(_PACKAGE, profile["available_study_languages"])
            self.assertEqual(profile["package_courses"], [{"course_id": _PACKAGE, "level": "A1", "title": "Test course"}])
            invalid = self.endpoint("post", "answer/", data={**_CHOICE, "selected_index": True})
            self.assertEqual(invalid.status_code, 400)
            self.fail_write = True
            self.assertEqual(self.endpoint("post", "answer/", data=_CHOICE).status_code, 503)
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 0)
            self.fail_write = False
            with patch("polskiflow.package_course_views.timezone.localdate", return_value=date(2026, 12, 9)):
                saved = self.endpoint("post", "answer/", data=_CHOICE).json()["data"]
            self.assertTrue(saved["completion_saved"])
            with patch("polskiflow.package_course_views.timezone.localdate", return_value=date(2026, 12, 10)):
                self.assertTrue(self.endpoint("post", "answer/", data=_CHOICE).json()["data"]["completion_saved"])
            self.assertEqual(self.study_rows["a", _PACKAGE, "cafe"]["completed_on"], "2026-12-09")
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 1)
