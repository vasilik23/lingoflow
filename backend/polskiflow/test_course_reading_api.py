from datetime import date
import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.content import reading_texts
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_reading import BY_ID, READING_BY_MISSION, reading_storage_key
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CourseReadingTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    reading = BY_ID[READING_BY_MISSION["cafe"]]
    owner = ("owner-token", "learner1", "es")

    def auth(self):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.owner[1], "fixture@example.com", study_language="es",
        ))

    def route(self, course="es", text_id=None):
        return f"/api/v1/courses/{course}/activities/reading-{text_id or self.reading.id}/reading/"

    def submit(self, answers, url=None):
        return self.client.post(url or self.route(), json.dumps({"answers": answers}),
                                content_type="application/json", **self.bearer)

    def test_completed_course_drill_leads_to_real_reading_then_shared_saved_progress(self):
        drill = interactive_storage_key("cafe", "phrase_builder")
        today = timezone.localdate()
        rows = {key: StudyRow(key, completed_on=today) for key in ("cafe", drill)}

        def finish(token, owner, course, key, day):
            self.assertEqual((token, owner, course), self.owner)
            return rows.setdefault(key, StudyRow(key, completed_on=day))

        continuation = "/api/v1/courses/es/activities/cafe/continuation/"
        with self.auth(), patch("polskiflow.lesson_continuation_api.load_study_rows", return_value=rows), patch(
            "polskiflow.course_reading_api.load_study_rows", return_value=rows,
        ) as load, patch("polskiflow.course_reading_api.finish_study_lesson", side_effect=finish) as save, patch(
            "polskiflow.course_reading_api.sync_mistake_changes",
        ) as sync, patch("polskiflow.api_views.load_reading_bookmarks") as polish:
            target = self.client.get(continuation, **self.bearer).json()["data"]["next"]
            self.assertEqual(target["kind"], "reading")
            path = f"/api/v1/courses/{target['course_id']}/activities/{target['activity_id']}/reading/"
            response = self.client.get(path, **self.bearer)
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            data = response.json()["data"]
            self.assertEqual(data["activity"], {"course_id": "es", "activity_id": target["activity_id"]})
            self.assertEqual(data["text"]["id"], self.reading.id)
            self.assertFalse(data["text"]["completed"])
            self.assertEqual(set(data["text"]["audio"]), {"normal", "slow"})
            self.assertEqual(set(data["text"]["questions"][0]), {"id", "prompt", "options"})
            load.assert_called_once_with(*self.owner)

            answers = {q.id: q.correct for q in self.reading.questions}
            first = self.reading.questions[0]
            answers[first.id] = (first.correct + 1) % len(first.options)
            result = self.submit(answers, path).json()["data"]
            self.assertTrue(result["passed"])
            self.assertTrue(result["completion_saved"])
            self.assertEqual(result["score"], len(answers) - 1)
            self.assertFalse(result["results"][0]["is_correct"])
            save.assert_called_once_with(*self.owner, reading_storage_key(self.reading.id), today)
            self.assertEqual(sync.call_args.kwargs["added"], [f"reading:{self.reading.id}:{first.id}"])
            self.assertTrue(self.client.get(path, **self.bearer).json()["data"]["text"]["completed"])
            following = self.client.get(continuation, **self.bearer).json()["data"]["next"]
            self.assertEqual(following["kind"], "lesson")
            polish.assert_not_called()

    def test_fail_incomplete_and_unavailable_never_report_saved(self):
        answers = {q.id: q.correct for q in self.reading.questions}
        wrong = {q.id: (q.correct + 1) % len(q.options) for q in self.reading.questions}
        with self.auth(), patch("polskiflow.course_reading_api.finish_study_lesson", return_value=None) as save, patch(
            "polskiflow.course_reading_api.sync_mistake_changes",
        ) as sync:
            for malformed in ({}, {k: True for k in answers}, {**answers, "extra": 0}):
                self.assertEqual(self.submit(malformed).status_code, 400)
            result = self.submit(wrong).json()["data"]
            self.assertFalse(result["passed"])
            self.assertFalse(result["completion_saved"])
            save.assert_not_called()
            sync.assert_called_once()
            self.assertEqual(self.submit(answers).status_code, 503)
            sync.assert_called_once()

    def test_bearer_only_and_strict_course_boundary(self):
        pl_id = reading_texts()[0]["id"]
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.api_views.load_reading_bookmarks", return_value={pl_id}), patch(
            "polskiflow.course_reading_api.load_study_rows",
        ) as rows:
            self.assertEqual(self.client.get(self.route()).status_code, 401)
            self.assertEqual(self.client.get(self.route("pl"), **self.bearer).status_code, 404)
            self.assertEqual(self.client.get(self.route("es", pl_id), **self.bearer).status_code, 404)
            self.assertEqual(self.client.get(self.route("it"), **self.bearer).status_code, 404)
            old = self.client.get(f"/api/v1/reading/{pl_id}/", **self.bearer).json()["data"]
            data = self.client.get(self.route("pl", pl_id), **self.bearer).json()["data"]
            self.assertEqual(data["activity"], {"course_id": "pl", "activity_id": f"reading-{pl_id}"})
            self.assertEqual(data["text"], old["text"])
            self.assertEqual(self.submit({}, self.route("pl", pl_id)).status_code, 404)
            rows.assert_not_called()
