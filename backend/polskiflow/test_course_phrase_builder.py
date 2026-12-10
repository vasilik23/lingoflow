import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.domain.phrase_order import InvalidPhraseOrder, grade_phrase_order
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_phrase_builder import EXERCISES
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CoursePhraseBuilderTests(TestCase):
    activity_id = interactive_storage_key("cafe", "phrase_builder")
    owner = ("owner-token", "learner1", "es")
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    solution = [EXERCISES["cafe"][1].index(i) for i in range(len(EXERCISES["cafe"][0]))]

    def submit(self, order, course="es", activity=None, **headers):
        route = f"/api/v1/courses/{course}/activities/{activity or self.activity_id}/answer/"
        return self.client.post(route, json.dumps({"position": 0, "token_order": order}),
                                content_type="application/json", **headers)

    def auth(self):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.owner[1], "fixture@example.com", study_language="es",
        ))

    def test_phrase_result_uses_canonical_course_key_and_acknowledges_only_a_saved_success(self):
        day = timezone.localdate()
        with self.auth(), patch("polskiflow.study_review_store.finish_study_lesson",
                                return_value=StudyRow(self.activity_id, completed_on=day)) as save:
            wrong = self.submit(self.solution[::-1], **self.bearer).json()["data"]
            self.assertFalse(wrong["correct"])
            self.assertFalse(wrong["completion_saved"])
            self.assertNotIn("correct_sentence", wrong)
            save.assert_not_called()
            for order in ([], [0] * len(self.solution), [False, *self.solution[1:]], [100, *self.solution[1:]]):
                self.assertEqual(self.submit(order, **self.bearer).status_code, 400)
            for _ in range(2):
                result = self.submit(self.solution, **self.bearer).json()["data"]
                self.assertTrue(result["completion_saved"])
                self.assertEqual(result["activity"], {"course_id": "es", "activity_id": self.activity_id})
            self.assertEqual(save.call_count, 2)
            self.assertTrue(all(call.args == (*self.owner, self.activity_id, day) for call in save.call_args_list))
            save.return_value = None
            self.assertEqual(self.submit(self.solution, **self.bearer).status_code, 503)

    def test_wrong_course_or_cookie_never_writes(self):
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.study_review_store.finish_study_lesson") as save:
            self.assertEqual(self.submit(self.solution).status_code, 401)
            self.assertEqual(self.submit(self.solution, course="pl", **self.bearer).status_code, 404)
            self.assertEqual(self.submit(self.solution, activity="int-nonexistent-phrase-builder", **self.bearer).status_code, 404)
            with override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
                self.assertEqual(self.submit(self.solution, **self.bearer).status_code, 404)
            save.assert_not_called()

    def test_duplicate_visible_parts_remain_interchangeable_without_reusing_slots(self):
        parts = ["dobrze", "Tak,", "dobrze"]
        self.assertTrue(grade_phrase_order(parts, [1, 0, 2], "Tak, dobrze dobrze"))
        self.assertTrue(grade_phrase_order(parts, [1, 2, 0], "Tak, dobrze dobrze"))
        self.assertFalse(grade_phrase_order(parts, [0, 1, 2], "Tak, dobrze dobrze"))
        with self.assertRaises(InvalidPhraseOrder):
            grade_phrase_order(parts, [1, 0, 0], "Tak, dobrze dobrze")
