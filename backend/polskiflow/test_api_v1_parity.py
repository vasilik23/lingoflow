"""Regression tests for API v1 parity: reading audio/self-check/EN, listening Piper media, profile/bootstrap fields, level filters, speaking scenarios, and Spanish study API."""

from datetime import date
import json
from unittest.mock import patch

from django.test import TestCase, override_settings

from polskiflow.auth import SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.study_review_store import StudyRow


def _progress(**overrides) -> DashboardProgress:
    data = {
        "display_name": "Kasia",
        "level": "B1",
        "streak_days": 4,
        "completed_lesson_ids": frozenset(),
        "available": True,
        "all_completed_lesson_ids": frozenset(),
        "active_days": 4,
        "daily_goal_lessons": 4,
        "daily_goal_minutes": 15,
    }
    data.update(overrides)
    return DashboardProgress(**data)


class ApiV1ParityTests(TestCase):
    def _auth_headers(self):
        return {"HTTP_AUTHORIZATION": "Bearer test-bearer-token"}

    @patch("polskiflow.auth.authenticate_access_token")
    @patch("polskiflow.api_views.load_reading_bookmarks", return_value=set())
    def test_reading_detail_includes_audio_url_self_check_and_translations(self, _bm, mocked_auth):
        mocked_auth.return_value = SupabaseUser("u-1", "u1@example.com")
        resp = self.client.get("/api/v1/reading/a2-paczka-do-wieczora/", **self._auth_headers())
        self.assertEqual(resp.status_code, 200)
        text = resp.json()["data"]["text"]
        self.assertIn("audio_url", text)
        self.assertTrue(text["audio_url"] is None or text["audio_url"].startswith("/static/"))
        self.assertIsInstance(text["self_check"], list)
        self.assertGreater(len(text["self_check"]), 0)
        self.assertIn("question", text["self_check"][0])
        self.assertIn("answer", text["self_check"][0])
        self.assertIn("translations", text)

    @patch("polskiflow.auth.authenticate_access_token")
    def test_listening_exposes_piper_media_urls(self, mocked_auth):
        mocked_auth.return_value = SupabaseUser("u-1", "u1@example.com")
        resp = self.client.get("/api/v1/listening/", **self._auth_headers())
        self.assertEqual(resp.status_code, 200)
        exercises = {item["id"]: item for item in resp.json()["data"]["exercises"]}
        for ex_id in ("travel-dialogue", "neighbourhood-message", "hybrid-work-message"):
            self.assertIn("media", exercises[ex_id])
            self.assertIn("full", exercises[ex_id]["media"])
            self.assertTrue(exercises[ex_id]["media"]["full"].startswith("/static/"))
        # Dialogue also exposes per-fragment Piper audio paths.
        self.assertTrue(exercises["travel-dialogue"]["fragments"][0].get("audio_path", "").startswith("/static/"))

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    @patch("polskiflow.auth.authenticate_access_token")
    @patch("polskiflow.api_views.load_dashboard_progress")
    @patch("polskiflow.api_views.load_personal_words", return_value=[])
    @patch("polskiflow.api_views.load_latest_lesson_draft_result")
    @patch("polskiflow.api_views.update_study_language")
    @patch("polskiflow.api_views.update_polish_exam_goal")
    def test_profile_and_bootstrap_expose_and_patch_study_language_and_exam_goal(
        self, mocked_exam, mocked_lang, mocked_draft, _words, mocked_prog, mocked_auth
    ):
        from polskiflow.lesson_draft_store import LessonDraftLoadResult

        mocked_auth.return_value = SupabaseUser("u-1", "u1@example.com", study_language="es", polish_exam_goal=True)
        mocked_prog.return_value = _progress()
        mocked_draft.return_value = LessonDraftLoadResult(True, None)

        boot = self.client.get("/api/v1/me/bootstrap/", **self._auth_headers())
        self.assertEqual(boot.status_code, 200)
        b_profile = boot.json()["data"]["profile"]
        self.assertEqual(b_profile["study_language"], "es")
        self.assertIn("pl", b_profile["available_study_languages"])
        self.assertIn("es", b_profile["available_study_languages"])
        self.assertTrue(b_profile["polish_exam_goal"])

        prof = self.client.get("/api/v1/me/profile/", **self._auth_headers())
        self.assertEqual(prof.status_code, 200)
        self.assertEqual(prof.json()["data"]["profile"]["study_language"], "es")
        self.assertTrue(prof.json()["data"]["profile"]["polish_exam_goal"])

        patch_resp = self.client.patch(
            "/api/v1/me/profile/",
            data=json.dumps({"study_language": "pl", "polish_exam_goal": False}),
            content_type="application/json",
            **self._auth_headers(),
        )
        self.assertEqual(patch_resp.status_code, 200)
        mocked_lang.assert_called_once_with("test-bearer-token", "pl")
        mocked_exam.assert_called_once_with("test-bearer-token", False)
        self.assertEqual(patch_resp.json()["data"]["profile"]["study_language"], "pl")
        self.assertFalse(patch_resp.json()["data"]["profile"]["polish_exam_goal"])

    @patch("polskiflow.auth.authenticate_access_token")
    def test_writing_and_interaction_support_level_filter_and_speaking_scenarios(self, mocked_auth):
        mocked_auth.return_value = SupabaseUser("u-1", "u1@example.com")

        w_resp = self.client.get("/api/v1/writing/?level=B1", **self._auth_headers())
        self.assertEqual(w_resp.status_code, 200)
        w_data = w_resp.json()["data"]
        self.assertEqual(w_data["selected_level"], "B1")
        self.assertTrue(w_data["prompts"])
        self.assertTrue(all(item["level"] == "B1" for item in w_data["prompts"]))

        w_bad = self.client.get("/api/v1/writing/?level=Z9", **self._auth_headers())
        self.assertEqual(w_bad.status_code, 400)

        i_resp = self.client.get("/api/v1/interaction/?level=A1", **self._auth_headers())
        self.assertEqual(i_resp.status_code, 200)
        i_data = i_resp.json()["data"]
        self.assertEqual(i_data["selected_level"], "A1")
        self.assertGreater(i_data["speaking_scenario_count"], 0)
        self.assertTrue(all("A1" in item["level"] for item in i_data["speaking_scenarios"]))

        i_bad = self.client.get("/api/v1/interaction/?level=Z9", **self._auth_headers())
        self.assertEqual(i_bad.status_code, 400)

    @patch("polskiflow.auth.authenticate_access_token")
    @patch("polskiflow.spanish_api_views.load_study_rows")
    @patch("polskiflow.spanish_api_views.finish_study_lesson")
    def test_spanish_study_endpoints_overview_lesson_action_and_interactive(
        self, mocked_finish, mocked_rows, mocked_auth
    ):
        mocked_auth.return_value = SupabaseUser("u-es", "es@example.com", study_language="es")
        today = date(2026, 12, 7)
        mocked_rows.return_value = {
            "cafe": StudyRow("cafe", completed_on=today, due_on=today),
            "int-cafe-phrase-builder": StudyRow("int-cafe-phrase-builder", completed_on=today),
        }
        mocked_finish.return_value = StudyRow("cafe", completed_on=today)

        ov = self.client.get("/api/v1/study/es/", **self._auth_headers())
        self.assertEqual(ov.status_code, 200)
        ov_data = ov.json()["data"]
        self.assertEqual(ov_data["lesson_count"], 35)
        self.assertEqual(ov_data["levels"], ["A1", "A2", "B1", "B2"])
        self.assertEqual(ov_data["completed_lesson_count"], 1)
        self.assertEqual(ov_data["interactive_count"], 35)
        self.assertEqual(ov_data["interactive_completed_count"], 1)

        lesson = self.client.get("/api/v1/study/es/lessons/cafe/", **self._auth_headers())
        self.assertEqual(lesson.status_code, 200)
        l_data = lesson.json()["data"]["lesson"]
        self.assertEqual(l_data["id"], "cafe")
        self.assertTrue(l_data["audio"]["dialogue_normal"].endswith("cafe-normal.mp3"))
        self.assertTrue(l_data["state"]["completed"])

        act = self.client.post(
            "/api/v1/study/es/lessons/cafe/action/",
            data=json.dumps({"action": "finish"}),
            content_type="application/json",
            **self._auth_headers(),
        )
        self.assertEqual(act.status_code, 200)
        self.assertTrue(act.json()["data"]["state"]["completed"])

        inter = self.client.get("/api/v1/study/es/interactive/?level=A1", **self._auth_headers())
        self.assertEqual(inter.status_code, 200)
        self.assertGreater(inter.json()["data"]["exercise_count"], 0)
        advanced = self.client.get("/api/v1/study/es/interactive/?level=B2", **self._auth_headers())
        self.assertEqual(advanced.status_code, 200)
        exercises = advanced.json()["data"]["exercises"]
        self.assertTrue(exercises)
        self.assertTrue(all(exercise["level"] == "B2" for exercise in exercises))
        audio = next(exercise for exercise in exercises if exercise["kind"] == "listening_gap")
        self.assertTrue(audio["audio_url"].endswith("-phrase-normal.mp3"))

        comp = self.client.post(
            "/api/v1/study/es/interactive/cafe/phrase-builder/complete/",
            **self._auth_headers(),
        )
        self.assertEqual(comp.status_code, 200)
        self.assertTrue(comp.json()["data"]["completed"])
