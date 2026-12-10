from datetime import timedelta
import json
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_pilot import vocab_storage_key
from polskiflow.spanish_reading import READINGS, reading_storage_key
from polskiflow.spanish_reading_vocab import reading_vocab_key
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CourseProgressTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    owner = ("owner-token", "learner1", "es")
    vocab_id = vocab_storage_key("cafe", 0)

    def auth(self, course="es"):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.owner[1], "fixture@example.com", study_language=course, spanish_level="A2",
        ))

    def load(self, course="active", **headers):
        return self.client.get(f"/api/v1/courses/{course}/progress/", **headers)

    def grade(self, card, rating, due, reviewed=None):
        return self.client.post(f"/api/v1/courses/es/activities/{card}/review/",
                                json.dumps({"rating": rating, "expected_due_on": due, "expected_reviewed_on": reviewed}),
                                content_type="application/json", **self.bearer)

    def test_spanish_active_progress_and_today_use_the_same_due_queue_across_levels(self):
        day = timezone.localdate()
        reading = READINGS[0]
        drill = interactive_storage_key("cafe", "phrase_builder")
        completed_reading = reading_storage_key(reading.id)
        glossary = reading_vocab_key(reading.id, 0)
        rows = {
            "cafe": StudyRow("cafe", due_on=day),  # Saving a phrase is not a completed lesson.
            self.vocab_id: StudyRow(self.vocab_id, due_on=day - timedelta(days=1)),
            glossary: StudyRow(glossary, due_on=day),
            "a1-family": StudyRow("a1-family", completed_on=day, due_on=day + timedelta(days=1)),
            drill: StudyRow(drill, completed_on=day), completed_reading: StudyRow(completed_reading, completed_on=day),
            "pl-leak": StudyRow("pl-leak", due_on=day), "int-fake-roleplay": StudyRow("int-fake-roleplay", completed_on=day),
        }
        with self.auth(), patch("polskiflow.course_progress_api.load_study_rows", return_value=rows) as store, patch(
            "polskiflow.api_views.load_study_rows", return_value=rows,
        ), patch("polskiflow.course_progress_api.load_personal_words") as polish:
            response = self.load(**self.bearer)
            self.assertIn("no-store", response["Cache-Control"])
            data = response.json()["data"]
            self.assertEqual(data["course_id"], "es")
            self.assertEqual(data["progress"], {"completed_lesson_count": 1, "completed_reading_count": 1, "completed_drill_count": 1})
            self.assertEqual([x["id"] for x in data["cards"]], [self.vocab_id, "cafe", glossary])
            self.assertTrue(all(x["prompt"] and x["answer"] for x in data["cards"]))
            today = self.client.get("/api/v1/me/bootstrap/?course=active", **self.bearer).json()["data"]
            self.assertEqual(today["today"]["due_review_count"], data["due_count"])
            self.assertEqual(today["progress"]["completed_lesson_count"], 0)  # Today shows the selected A2 level.
            store.assert_called_once_with(*self.owner)
            polish.assert_not_called()

    def test_polish_progress_and_review_keep_existing_owner_store_and_timestamps(self):
        day = timezone.localdate().isoformat()
        with self.auth("pl"), patch("polskiflow.course_progress_api.load_study_rows") as spanish, patch(
            "polskiflow.course_progress_api.load_dashboard_progress",
            return_value=SimpleNamespace(available=True, all_completed_lesson_ids={"one", "two"}),
        ), patch("polskiflow.course_progress_api.load_personal_words", return_value=[
            {"id": "p1", "word": "słowo", "translation": "слово", "next_review_date": day,
             "last_reviewed_at": "2026-12-01T10:00:00Z"},
        ]) as words:
            data = self.load(**self.bearer).json()["data"]
            self.assertEqual(data["course_id"], "pl")
            self.assertEqual(data["progress"], {"completed_lesson_count": 2})
            self.assertEqual(data["cards"][0]["reviewed_at"], "2026-12-01T10:00:00Z")
            words.assert_called_once_with(*self.owner[:2])
            spanish.assert_not_called()

    def test_spanish_rating_passes_through_existing_scheduler_rejects_stale_or_missing(self):
        day = timezone.localdate()
        key = self.vocab_id
        rows = {key: StudyRow(key, due_on=day)}
        next_day = day + timedelta(days=3)
        with self.auth(), patch("polskiflow.course_progress_api.load_study_rows", return_value=rows) as get, patch(
            "polskiflow.course_progress_api.complete_study_review",
            return_value=StudyRow(key, due_on=next_day, last_reviewed_on=day),
        ) as review:
            self.assertEqual(self.grade(key, "good", day.isoformat()).status_code, 400)
            self.assertEqual(self.grade(key, "recalled", "20261210").status_code, 400)
            self.assertEqual(self.grade("not-a-card", "hard", day.isoformat()).status_code, 404)
            self.assertEqual(self.grade(key, "hard", (day - timedelta(days=1)).isoformat()).status_code, 409)
            review.assert_not_called()
            receipt = self.grade(key, "recalled", day.isoformat()).json()["data"]
            self.assertEqual(receipt["next_review_date"], next_day.isoformat())
            self.assertEqual(receipt["activity"], {"course_id": "es", "activity_id": key})
            review.assert_called_once_with(*self.owner, key, day, rating="recalled")
            rows[key] = StudyRow(key, due_on=next_day, last_reviewed_on=day)
            self.assertEqual(self.grade(key, "recalled", day.isoformat()).status_code, 409)
            review.assert_called_once()
            get.return_value = None
            self.assertEqual(self.load(**self.bearer).status_code, 503)

    def test_bearer_only_and_unknown_course_does_not_read_progress(self):
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.course_progress_api.load_study_rows") as store:
            self.assertEqual(self.load().status_code, 401)
            self.assertEqual(self.load("it", **self.bearer).status_code, 404)
            store.assert_not_called()
