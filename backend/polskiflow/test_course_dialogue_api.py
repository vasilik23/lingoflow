import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.domain.interaction_scenarios import SCENARIOS, SEQUENCE_SCENARIOS
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CourseDialogueTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    owner = ("owner-token", "learner1", "es")
    dialogue_id = interactive_storage_key("shopping", "roleplay")

    def auth(self):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.owner[1], "fixture@example.com", study_language="es",
        ))

    def route(self, course="es", activity=None):
        return f"/api/v1/courses/{course}/activities/{activity or self.dialogue_id}/dialogue/"

    def advance(self, choices, course="es", activity=None):
        return self.client.post(self.route(course, activity), json.dumps({"choices": choices}),
                                content_type="application/json", **self.bearer)

    def test_spanish_serves_only_current_turn_and_saves_valid_successful_history(self):
        day = timezone.localdate()
        with self.auth(), patch("polskiflow.course_dialogue_api.finish_study_lesson",
                                return_value=StudyRow(self.dialogue_id, completed_on=day)) as save:
            start = self.client.get(self.route(), **self.bearer)
            self.assertIn("no-store", start["Cache-Control"])
            data = start.json()["data"]
            self.assertEqual(data["status"], "continue")
            self.assertEqual(data["explanation"], "")
            self.assertEqual(set(data["turn"]), {"line", "choices"})
            self.assertEqual(set(data["turn"]["choices"][0]), {"id", "text"})
            for order in ([], [0], ["price"], ["17"], ["0", "0", "0"], ["0"] * 17):
                self.assertEqual(self.advance(order).status_code, 400)
            turn = self.advance(["0"]).json()["data"]
            self.assertEqual(turn["status"], "continue")
            self.assertIn("pan", turn["turn"]["line"])
            miss = self.advance(["0", "1"]).json()["data"]
            self.assertEqual(miss["status"], "miss")
            self.assertTrue(miss["explanation"])
            self.assertFalse(miss["completion_saved"])
            save.assert_not_called()
            for good in (["0", "0"], ["1", "0"]):
                success = self.advance(good).json()["data"]
                self.assertEqual(success["status"], "success")
                self.assertEqual(success["turn"]["choices"], [])
                self.assertEqual(success["activity"], {"course_id": "es", "activity_id": self.dialogue_id})
                self.assertTrue(success["completion_saved"])
            self.assertEqual(save.call_count, 2)
            self.assertTrue(all(call.args == (*self.owner, self.dialogue_id, day) for call in save.call_args_list))
            save.return_value = None
            self.assertEqual(self.advance(["0", "0"]).status_code, 503)

    def test_polish_preserves_legacy_feedback_without_a_progress_write(self):
        scenario = SCENARIOS[0]
        with self.auth(), patch("polskiflow.course_dialogue_api.finish_study_lesson") as save:
            opener = self.client.get(self.route("pl", scenario.id), **self.bearer).json()["data"]
            self.assertEqual(opener["turn"]["line"], scenario.prompt)
            self.assertEqual(opener["turn"]["choices"], [{"id": x.id, "text": x.text} for x in scenario.options])
            for option in scenario.options:
                old = self.client.post(f"/api/v1/interaction/{scenario.id}/answer/",
                                       {"option_id": option.id}, content_type="application/json", **self.bearer).json()["data"]
                data = self.advance([option.id], "pl", scenario.id).json()["data"]
                self.assertEqual(data["status"] == "success", old["correct"])
                self.assertEqual(data["explanation"], old["explanation"])
                self.assertEqual(data["correct_option_id"], old["correct_option_id"])
                self.assertFalse(data["completion_saved"])
            self.assertEqual(self.advance([scenario.correct_option_id], "es", scenario.id).status_code, 404)
            self.assertEqual(self.advance(["0"], "pl").status_code, 404)
            self.assertEqual(self.advance(["0"], "pl", SEQUENCE_SCENARIOS[0].id).status_code, 404)
            save.assert_not_called()

    def test_bearer_only_and_spanish_rollout_flag(self):
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.course_dialogue_api.finish_study_lesson") as save:
            self.assertEqual(self.client.get(self.route()).status_code, 401)
            with override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
                self.assertEqual(self.client.get(self.route(), **self.bearer).status_code, 404)
            save.assert_not_called()
