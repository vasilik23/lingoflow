import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_listening_gap import listening_gap_context
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CourseListeningTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    token_scope = ("owner-token", "learner1", "es")
    gap_id = interactive_storage_key("introductions", "listening_gap")

    def auth(self, course="es", level="A1"):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.token_scope[1], "fixture@example.com", study_language=course, spanish_level=level,
        ))

    def load(self, course="active", **headers):
        return self.client.get(f"/api/v1/courses/{course}/listening/", **headers)

    def answer(self, course, activity, question, index):
        return self.client.post(f"/api/v1/courses/{course}/activities/{activity}/listening/answer/",
                                json.dumps({"question_id": question, "selected_index": index}),
                                content_type="application/json", **self.bearer)

    def test_active_spanish_uses_only_profile_level_and_owner_completion_with_real_audio(self):
        day = timezone.localdate()
        with self.auth(), patch("polskiflow.course_listening_api.load_study_rows",
                                return_value={self.gap_id: StudyRow(self.gap_id, completed_on=day)}) as store:
            response = self.load(**self.bearer)
            self.assertIn("no-store", response["Cache-Control"])
            data = response.json()["data"]
            self.assertEqual(data["course_id"], "es")
            self.assertEqual({row["level"] for row in data["exercises"]}, {"A1"})
            row = next(item for item in data["exercises"] if item["id"] == self.gap_id)
            self.assertTrue(row["completed"])
            self.assertEqual(row["speech_locale"], "es-ES")
            self.assertIn("introductions-phrase-normal.mp3", row["media"]["full"])
            self.assertIn("introductions-phrase-slow.mp3", row["media"]["slow"])
            self.assertEqual(set(row["questions"][0]), {"id", "prompt", "options"})
            store.assert_called_once_with(*self.token_scope)

    def test_spanish_correct_answer_writes_existing_id_wrong_answer_only_prompts_retry(self):
        ctx = listening_gap_context(BY_ID["introductions"])
        correct = ctx["answer_index"]
        day = timezone.localdate()
        with self.auth(), patch("polskiflow.course_listening_api.finish_study_lesson",
                                return_value=StudyRow(self.gap_id, completed_on=day)) as save:
            wrong = self.answer("es", self.gap_id, "gap", (correct + 1) % len(ctx["choices"])).json()["data"]
            self.assertFalse(wrong["correct"])
            self.assertIsNone(wrong["correct_index"])
            self.assertFalse(wrong["completion_saved"])
            save.assert_not_called()
            self.assertEqual(self.answer("es", self.gap_id, "gap", True).status_code, 400)
            self.assertEqual(self.answer("es", self.gap_id, "another-question", correct).status_code, 400)
            outcome = self.answer("es", self.gap_id, "gap", correct).json()["data"]
            self.assertTrue(outcome["completion_saved"])
            self.assertEqual(outcome["activity"], {"course_id": "es", "activity_id": self.gap_id})
            save.assert_called_once_with(*self.token_scope, self.gap_id, day)
            save.return_value = None
            self.assertEqual(self.answer("es", self.gap_id, "gap", correct).status_code, 503)

    def test_polish_catalogue_and_checks_match_legacy_and_never_touch_spanish_progress(self):
        with self.auth(), patch("polskiflow.course_listening_api.load_study_rows") as rows, patch(
            "polskiflow.course_listening_api.finish_study_lesson",
        ) as save:
            forced_pl = self.load("pl", **self.bearer).json()["data"]
            old = self.client.get("/api/v1/listening/", **self.bearer).json()["data"]["exercises"]
            self.assertEqual(forced_pl["exercises"], [{**item, "speech_locale": "pl-PL"} for item in old])
            outcome = self.answer("pl", "travel-dialogue", "dialogue_main", 0).json()["data"]
            self.assertTrue(outcome["correct"])
            self.assertFalse(outcome["completion_saved"])
            self.assertEqual(self.answer("pl", self.gap_id, "gap", 0).status_code, 404)
            self.assertEqual(self.answer("es", "travel-dialogue", "dialogue_main", 0).status_code, 404)
            self.assertEqual(self.answer("active", self.gap_id, "gap", 0).status_code, 404)
            rows.assert_not_called()
            save.assert_not_called()

    def test_account_sync_failure_is_not_an_empty_spanish_library_and_cookie_not_enough(self):
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.course_listening_api.load_study_rows", return_value=None):
            self.assertEqual(self.load().status_code, 401)
            self.assertEqual(self.load(**self.bearer).status_code, 503)
        with self.auth("pl"):
            self.assertEqual(self.load(**self.bearer).json()["data"]["course_id"], "pl")
