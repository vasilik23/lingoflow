import json
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.staticfiles import finders
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.lesson_draft_store import LessonDraftLoadResult
from polskiflow.domain.unified_catalog import CatalogError
from polskiflow.package_courses import PACKAGE_COURSES, PackageCourse, load_package_course
from polskiflow.progress_store import DashboardProgress

_FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "isolated-third-course.json"
_WEB_FIXTURE = _FIXTURE.with_name("isolated-third-course-web.json")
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

    def test_multilevel_web_package_does_not_expand_native_v1(self):
        value = json.loads(_FIXTURE.read_text(encoding="utf-8"))
        initial = value["catalog"]["levels"][0]["topics"][0]
        title = {"ru": "Пересадка", "pl": "Przesiadka", "en": "Change trains"}
        value["catalog"]["levels"].append({
            "id": "A2",
            "topics": [{"id": initial["id"], "title": title, "activities": [{
                "activity_id": "train-change", "source_id": "train-change",
                "kind": "lesson", "mode": "quiz", "title": title,
            }]}],
        })
        value["choices"]["train-change"] = next(iter(value["choices"].values()))
        package = PackageCourse(value)
        with patch.dict(PACKAGE_COURSES, {package.id: package}, clear=True):
            self.select_web(_PACKAGE)
            upper = reverse("package-course-lesson", args=(_PACKAGE, "train-change"))
            page = self.browser.get("/learn/")
            self.assertContains(page, 'data-package-level="A1"')
            self.assertContains(page, 'data-package-level="A2"')
            self.assertContains(page, f'href="{upper}"')
            self.assertEqual(self.browser.get(upper).context["lesson"]["level"], "A2")
            self.assertContains(self.browser.get(upper), "Test course · A2")
            search = self.browser.get(reverse("global-search"), {"q": "Change trains"})
            self.assertContains(search, upper)
            self.assertContains(search, "A2")
            for key in ("cafe", "goodbye"):
                self.study_rows["a", _PACKAGE, key] = self.row("a", _PACKAGE, key, "2026-12-10")
            today = self.browser.get("/")
            self.assertContains(today, f'data-study-today-primary href="{upper}"')
            self.assertEqual(today.context["display_level"], "A2")
            self.assertEqual(self.endpoint("get", activity="train-change").status_code, 404)
            self.assertEqual(self.endpoint("post", "answer/", activity="train-change", data=_CHOICE).status_code, 404)
            self.assertEqual(self.endpoint("get", "continuation/", activity="goodbye").json()["data"]["next"], None)
            native = self.bootstrap()
            self.assertEqual(native["profile"]["level"], "A1")
            self.assertEqual(native["today"]["tasks"], [])
            csrf = self.browser.cookies["csrftoken"].value
            result = self.browser.post(upper, {"selected_index": 0, "csrfmiddlewaretoken": csrf})
            self.assertContains(result, "data-course-result")
            self.assertIn(("a", _PACKAGE, "train-change"), self.writes)
            self.assertEqual(self.browser.get("/learn/").context["completed_count"], 3)
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 2)

    def test_web_formats_are_discoverable_and_isolated_from_native_flow(self):
        course = load_package_course(_WEB_FIXTURE)
        with patch.dict(PACKAGE_COURSES, {course.id: course}, clear=True):
            self.select_web(_PACKAGE)
            reading = reverse("package-course-lesson", args=(_PACKAGE, "reading-menu"))
            typed = reverse("package-course-lesson", args=(_PACKAGE, "typed-order"))
            goodbye = reverse("package-course-lesson", args=(_PACKAGE, "goodbye"))
            self.assertContains(self.browser.get("/learn/"), f'href="{reading}"')
            self.assertContains(self.browser.get("/learn/"), f'href="{typed}"')
            self.assertEqual(self.endpoint("post", "answer/", data=_CHOICE).status_code, 200)
            self.assertContains(self.browser.get("/"), f'href="{reading}"')
            self.assertEqual(self.bootstrap()["today"]["tasks"][0]["id"], "goodbye")
            self.assertEqual(self.endpoint("get", "continuation/").json()["data"]["next"]["activity_id"], "goodbye")
            for activity in ("reading-menu", "typed-order"):
                self.assertEqual(self.endpoint("get", activity=activity).status_code, 404)
                self.assertEqual(self.endpoint("post", "answer/", data=_CHOICE, activity=activity).status_code, 404)
                self.assertEqual(self.endpoint("get", "continuation/", activity=activity).status_code, 404)

            for lang, prompt in (("ru", "Что заказала Марта"), ("pl", "Co Marta zamówiła"),
                                 ("en", "What did Marta order")):
                self.browser.cookies["django_language"] = lang
                page = self.browser.get(reading)
                self.assertContains(page, 'lang="it"')
                self.assertContains(page, "Marta entra in un bar")
                self.assertContains(page, prompt)
                self.assertContains(page, 'name="answer"')
                self.assertNotContains(page, "The first paragraph says Marta ordered tea.")
            self.assertNotContains(self.browser.get(typed), "per favore, un caffè")
            self.assertEqual(self.browser.post(reading, {"answer": "tè"}).status_code, 403)

            csrf = self.browser.cookies["csrftoken"].value
            def submit(path, **data):
                return self.browser.post(path, {**data, "csrfmiddlewaretoken": csrf})

            for data in ({"answer": " "}, {"answer": "x" * 161}, {"answer": ["tè", "tè"]},
                         {"answer": "tè", "selected_index": 0}):
                self.assertContains(submit(reading, **data), 'aria-invalid="true"', status_code=400)
            wrong = submit(reading, answer="te")
            self.assertContains(wrong, 'value="te"')
            self.assertNotContains(wrong, "data-next-course-lesson")
            self.assertEqual(self.writes, [("a", _PACKAGE, "cafe")])
            self.fail_write = True
            retry = submit(reading, answer="un tè")
            self.assertContains(retry, 'value="un tè"', status_code=503)
            self.assertNotContains(retry, "data-next-course-lesson", status_code=503)
            self.fail_write = False
            self.assertContains(submit(reading, answer="  UN  te\u0300  "), f'href="{typed}"')
            self.assertContains(self.browser.get("/"), f'href="{typed}"')
            self.assertContains(submit(typed, answer="PER FAVORE, UN CAFFÈ"), f'href="{goodbye}"')
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 1)
            listening = reverse("package-course-lesson", args=(_PACKAGE, "cafe-listening"))
            self.assertContains(submit(goodbye, selected_index=1), f'data-next-course-lesson href="{listening}"')
            self.assertContains(self.browser.get("/"), f'href="{listening}"')
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 2)
            self.assertEqual(self.bootstrap("b")["today"]["tasks"][0]["id"], "cafe")
            self.assertNotIn(("b", _PACKAGE, "reading-menu"), self.study_rows)
            self.assertEqual(self.study_rows["a", "es", "cafe"]["completed_on"], "2026-12-07")
            self.assertEqual(self.select_web("es").status_code, 302)
            self.assertEqual(self.browser.get(reading).status_code, 404)
            self.assertEqual(self.bootstrap()["course_id"], "es")


    def test_web_listening_and_phrase_builder_keep_the_solution_on_the_server(self):
        course = load_package_course(_WEB_FIXTURE)
        with patch.dict(PACKAGE_COURSES, {course.id: course}, clear=True):
            self.select_web(_PACKAGE)
            for activity in ("cafe", "reading-menu", "typed-order", "goodbye"):
                self.study_rows["a", _PACKAGE, activity] = self.row("a", _PACKAGE, activity, "2026-12-09")
            listen, order = (reverse("package-course-lesson", args=(_PACKAGE, key))
                             for key in ("cafe-listening", "cafe-phrase"))
            self.assertContains(self.browser.get("/"), f'href="{listen}"')
            for key in ("cafe-listening", "cafe-phrase"):
                for verb, suffix in (("get", ""), ("get", "continuation/"), ("post", "answer/")):
                    data = _CHOICE if verb == "post" else None
                    self.assertEqual(self.endpoint(verb, suffix, data=data, activity=key).status_code, 404)
            self.assertFalse(self.bootstrap()["today"]["tasks"])
            audio = self.browser.get(listen)
            for suffix in ("", "-slow"):
                name = f"polskiflow/audio/fixtures/it-cafe-gap{suffix}.mp3"
                self.assertIsNotNone(finders.find(name))
                self.assertContains(audio, f'src="/static/{name}"')
            self.assertNotContains(audio, "caffè")
            self.assertContains(audio, "<strong>____</strong>", html=True)
            self.assertEqual(self.browser.post(listen, {"answer": "caffè"}).status_code, 403)
            csrf = self.browser.cookies["csrftoken"].value
            def submit(path, **data):
                return self.browser.post(path, {**data, "csrfmiddlewaretoken": csrf})
            self.assertContains(submit(listen, answer="caffe"), "Try the slower recording")
            self.assertNotContains(submit(listen, answer="caffe"), "You heard caffè")
            self.assertEqual(self.writes, [])
            self.assertContains(submit(listen, answer="CAFFE\u0300"), f'data-next-course-lesson href="{order}"')
            phrase = self.browser.get(order)
            self.assertContains(phrase, 'name="token_order"', count=3)
            self.assertNotContains(phrase, "Vorrei un tè, per favore.")
            for data in ({"token_order": [0, 0, 1]}, {"token_order": [0, 1]}, {"token_order": [0, 1, 9]},
                         {"token_order": [1, 2, 0], "answer": "extra"}):
                self.assertContains(submit(order, **data), "Use each phrase part exactly once", status_code=400)
            wrong = submit(order, token_order=[0, 1, 2])
            self.assertContains(wrong, 'value="0" selected')
            self.assertContains(wrong, "Start with the polite way")
            self.assertNotContains(wrong, "Vorrei un tè, per favore.")
            self.assertEqual(self.writes, [("a", _PACKAGE, "cafe-listening")])
            self.fail_write = True
            retry = submit(order, token_order=[1, 2, 0])
            self.assertContains(retry, 'value="1" selected', status_code=503)
            self.assertNotContains(retry, "data-next-course-lesson", status_code=503)
            self.fail_write = False
            self.assertContains(submit(order, token_order=[1, 2, 0]), 'href="/learn/"')
            self.assertNotContains(self.browser.get("/"), "data-study-today-primary")
            self.assertEqual(self.bootstrap()["progress"]["completed_lesson_count"], 2)
            self.assertEqual(self.bootstrap("b")["today"]["tasks"][0]["id"], "cafe")


class WebPackageValidationTests(SimpleTestCase):
    def test_bad_web_content_cannot_be_loaded(self):
        for invalid in ("missing_source", "overlap", "empty_answers", "too_long", "missing_passage",
                        "invalid_quiz_passage", "choice_only_reading"):
            with self.subTest(invalid=invalid):
                payload = json.loads(_WEB_FIXTURE.read_text(encoding="utf-8"))
                web = payload["web_text"]
                if invalid == "missing_source":
                    del web["sample-reading"]
                elif invalid == "overlap":
                    web["sample-greeting"] = web["sample-order"]
                elif invalid == "empty_answers":
                    web["sample-order"]["answers"] = []
                elif invalid == "too_long":
                    web["sample-order"]["answers"] = ["x" * 161]
                elif invalid == "missing_passage":
                    del web["sample-reading"]["paragraphs"]
                elif invalid == "invalid_quiz_passage":
                    web["sample-order"]["paragraphs"] = [" "]
                else:
                    del web["sample-reading"]
                    payload["choices"]["sample-reading"] = payload["choices"]["sample-greeting"]
                with self.assertRaises(CatalogError):
                    PackageCourse(payload)


    def test_bad_listening_and_phrase_packages_cannot_load(self):
        for invalid in ("no_audio", "broken_gap", "no_retry", "duplicate_part", "bool_part", "unshuffled"):
            with self.subTest(invalid=invalid):
                payload = json.loads(_WEB_FIXTURE.read_text(encoding="utf-8"))
                activities = payload["catalog"]["levels"][0]["topics"][0]["activities"]
                text = payload["web_text"]["sample-listening"]
                phrase = payload["web_order"]["sample-phrase"]
                if invalid == "no_audio":
                    del next(row for row in activities if row["kind"] == "listening_gap")["audio"]
                elif invalid == "broken_gap":
                    text["gap"] = ["", ""]
                elif invalid == "no_retry":
                    del text["retry"]
                elif invalid == "duplicate_part":
                    phrase["order"] = [1, 1, 0]
                elif invalid == "bool_part":
                    phrase["order"] = [True, 2, 0]
                else:
                    phrase["order"] = [0, 1, 2]
                with self.assertRaises(CatalogError):
                    PackageCourse(payload)
