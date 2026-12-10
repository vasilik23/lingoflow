import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
class CourseCheckpointTests(TestCase):
    def setUp(self):
        mocked = patch("polskiflow.auth.authenticate_access_token")
        self.auth = mocked.start()
        self.addCleanup(mocked.stop)
        self.bearer = {"HTTP_AUTHORIZATION": "Bearer fixture"}
        self.client.cookies[ACCESS_COOKIE] = "fixture"

    def learner(self, course, level="A2", owner="learner"):
        self.auth.return_value = SupabaseUser(owner, f"{owner}@example.test",
                                             study_language=course, spanish_level=level)

    def test_api_matches_web_question_order_and_grade_for_both_courses(self):
        for course, level in (("pl", "B2"), ("es", "A1"), ("es", "B2")):
            with self.subTest(course=course, level=level):
                self.learner(course)
                listing = self.client.get(f"/api/v1/courses/{course}/checkpoints/", {"level": level}, **self.bearer)
                self.assertEqual(listing.status_code, 200)
                self.assertEqual(listing["Cache-Control"], "private, no-store")
                data = listing.json()["data"]
                self.assertEqual((data["course_id"], data["level"]), (course, level))
                self.assertTrue(data["checkpoints"])
                ref = data["checkpoints"][0]
                web = reverse("unit-checkpoint", args=(course, level.lower(), ref["unit_id"]))
                web_data = self.client.get(web).context["questions"]
                endpoint = f'/api/v1/courses/{course}/checkpoints/{level}/{ref["unit_id"]}/'
                quiz = self.client.get(endpoint, **self.bearer).json()["data"]
                self.assertEqual(quiz["questions"], [
                    {key: q[key] for key in ("key", "options", "prompt", "subject")} for q in web_data
                ])
                answers = {q["key"]: q["correct"] for q in web_data}
                self.assertEqual(ref["question_count"], len(answers))
                valid = self.client.post(endpoint, {"version": quiz["version"], "answers": answers},
                                         content_type="application/json", **self.bearer).json()["data"]
                self.assertTrue(valid["passed"])
                self.assertEqual(valid["score"], len(answers))
                self.assertFalse(any(key.startswith("unit-checkpoints:") for key in self.client.session.keys()))
                first = web_data[0]
                answers[first["key"]] = (first["correct"] + 1) % len(first["options"])
                payload = {"version": quiz["version"], "answers": answers}
                for _ in range(2):
                    wrong = self.client.post(endpoint, payload, content_type="application/json", **self.bearer).json()["data"]
                    self.assertFalse(wrong["passed"])
                    self.assertEqual(wrong["score"], len(answers) - 1)
                    self.assertFalse(wrong["questions"][0]["correct"])
                self.assertEqual(wrong["score"], self.client.post(web, answers).context["score"])

    def test_active_course_resolves_profile_level_and_never_switches_on_incorrect_unit(self):
        self.learner("es", "B1")
        route = "/api/v1/courses/active/checkpoints/"
        data = self.client.get(route, **self.bearer).json()["data"]
        self.assertEqual((data["course_id"], data["level"]), ("es", "B1"))
        self.assertEqual(self.client.get(route + "?level=A1&level=A2", **self.bearer).status_code, 400)
        for route in ("/api/v1/courses/it/checkpoints/", "/api/v1/courses/es/checkpoints/C2/",
                      "/api/v1/courses/pl/checkpoints/A1/a2-reschedule/",
                      "/api/v1/courses/es/checkpoints/A2/introductions/"):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route, **self.bearer).status_code, 404)
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
            self.assertEqual(self.client.get("/api/v1/courses/es/checkpoints/", **self.bearer).status_code, 404)

    def test_rejects_stale_incomplete_and_out_of_range_submission(self):
        self.learner("es")
        route = "/api/v1/courses/es/checkpoints/A1/introductions/"
        self.assertEqual(self.client.get(route).status_code, 401)  # Browser cookie is not enough.
        detail = self.client.get(route, **self.bearer).json()["data"]
        answers = {q["key"]: 0 for q in detail["questions"]}
        key = next(iter(answers))
        valid = {"version": detail["version"], "answers": answers}
        for payload, expected in (
            ({**valid, "version": "0" * 64}, 409),
            ({**valid, "answers": {}}, 400),
            ({**valid, "answers": {**answers, "other": 0}}, 400),
            ({**valid, "answers": {**answers, key: True}}, 400),
            ({**valid, "answers": {**answers, key: 99}}, 400),
        ):
            with self.subTest(payload=payload):
                response = self.client.post(route, json.dumps(payload), content_type="application/json", **self.bearer)
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("questions", response.json())
        self.assertEqual(self.client.post(route, answers, **self.bearer).status_code, 415)
        self.assertEqual(self.client.post(route, b"x" * 4100, content_type="application/json",
                                          **self.bearer).status_code, 413)
