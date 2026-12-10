import json
from datetime import date, datetime, timezone
from unittest.mock import patch

from django.test import TestCase, override_settings

from polskiflow.auth import SupabaseUser
from polskiflow.learning.models import Lesson
from polskiflow.lesson_draft_store import LessonDraftLoadResult
from polskiflow.progress_store import DashboardProgress
from polskiflow.spanish_lessons import CAFE, LESSONS
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class ActiveTodayTests(TestCase):
    endpoint = "/api/v1/me/bootstrap/"
    bearer = {"HTTP_AUTHORIZATION": "Bearer fixture"}

    def authenticate(self, course="es", level="A1"):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "learner1", "fixture@example.com", study_language=course, spanish_level=level,
        ))

    def spanish_today(self):
        return self.client.get(self.endpoint, {"course": "active"}, **self.bearer)

    def test_from_spanish_today_through_answer_and_saved_result_to_next_lesson(self):
        # Even with a phrase saved for later review, the lesson is not complete.
        rows = {"cafe": StudyRow("cafe", due_on=date(2026, 12, 14))}
        calls = []

        def finish(token, owner, course, lesson_id, today):
            calls.append((token, owner, course, lesson_id))
            rows[lesson_id] = StudyRow(lesson_id, today, rows[lesson_id].due_on)
            return rows[lesson_id]

        with self.authenticate(), patch(
            "polskiflow.api_views.load_study_rows", return_value=rows,
        ) as spanish, patch("polskiflow.api_views.load_dashboard_progress") as polish, patch(
            "polskiflow.spanish_api_views.finish_study_lesson", side_effect=finish,
        ):
            response = self.spanish_today()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            launch = response.json()["data"]["today"]["tasks"][0]["activity"]
            self.assertEqual(launch, {"course_id": "es", "activity_id": CAFE.id})
            self.assertEqual(response.json()["data"]["progress"]["streak_days"], 0)
            spanish.assert_called_once_with("fixture", "learner1", "es")
            answer = self.client.post(
                f"/api/v1/courses/{launch['course_id']}/activities/{launch['activity_id']}/answer/",
                json.dumps({"position": 0, "selected_index": int(CAFE.correct_answers[0])}),
                content_type="application/json", **self.bearer,
            )
            self.assertTrue(answer.json()["data"]["correct"])
            self.assertEqual(self.spanish_today().json()["data"]["today"]["tasks"][0]["activity"], launch)
            saved = self.client.post(
                f"/api/v1/study/es/lessons/{launch['activity_id']}/action/", '{"action":"finish"}',
                content_type="application/json", **self.bearer,
            )
            self.assertTrue(saved.json()["data"]["state"]["completed"])
            after = self.spanish_today().json()["data"]
            self.assertEqual(after["today"]["tasks"][0]["activity"], {
                "course_id": "es", "activity_id": next(m.id for m in LESSONS if m.level == "A1" and m.id != CAFE.id),
            })
            self.assertEqual(after["progress"]["completed_lesson_count"], 1)
            self.assertEqual(after["progress"]["streak_days"], 1)
            polish.assert_not_called()
        self.assertEqual(calls, [("fixture", "learner1", "es", CAFE.id)])

    def test_selected_level_unavailable_and_empty_never_fall_into_polish(self):
        b2 = [lesson for lesson in LESSONS if lesson.level == "B2"]
        with self.authenticate(level="B2"), patch("polskiflow.api_views.load_dashboard_progress") as polish, patch(
            "polskiflow.api_views.load_study_rows",
        ) as spanish:
            spanish.return_value = {}
            self.assertEqual(self.spanish_today().json()["data"]["today"]["tasks"][0]["id"], b2[0].id)
            spanish.return_value = {lesson.id: StudyRow(lesson.id, date.today()) for lesson in b2}
            snapshot = self.spanish_today().json()["data"]
            self.assertEqual(snapshot["profile"]["level"], "B2")
            self.assertEqual(snapshot["today"]["tasks"], [])
            spanish.return_value = None
            self.assertEqual(self.spanish_today().status_code, 503)
            polish.assert_not_called()

    def test_polish_plan_remains_compatible_and_has_scoped_references_only_on_opt_in(self):
        draft = LessonDraftLoadResult(True, {"lesson_id": "pl-test", "step_index": 1})
        with self.authenticate(course="pl"), patch(
            "polskiflow.api_views.load_dashboard_progress",
            return_value=DashboardProgress("Test", "A1", 0, frozenset(), True),
        ), patch("polskiflow.api_views.load_personal_words", return_value=[]), patch(
            "polskiflow.api_views.load_latest_lesson_draft_result", return_value=draft,
        ), patch("polskiflow.api_views.tasks", return_value=[
            {"id": "pl-test", "title": "Test", "kind": "quiz", "level": "A1"},
        ]):
            legacy = self.client.get(self.endpoint, **self.bearer).json()["data"]
            scoped = self.spanish_today().json()["data"]
            self.assertNotIn("course_id", legacy)
            self.assertNotIn("activity", legacy["today"]["tasks"][0])
            self.assertEqual(scoped["course_id"], "pl")
            self.assertEqual(scoped["today"]["resume"]["activity"], {"course_id": "pl", "activity_id": "pl-test"})
            self.assertEqual(scoped["today"]["tasks"][0]["activity"], scoped["today"]["resume"]["activity"])
            self.assertEqual(self.client.get(self.endpoint, {"course": "es"}, **self.bearer).status_code, 400)
            self.assertEqual(self.client.get(self.endpoint + "?course=active&course=active", **self.bearer).status_code, 400)

    def test_polish_today_keeps_its_own_answer_result_and_next_lesson(self):
        lessons = [
            {"id": item, "title": item, "kind": "quiz", "level": "A1", "minutes": 5}
            for item in ("pl-first", "pl-next")
        ]
        Lesson.objects.create(id="pl-first", kind="quiz", title="First")
        completed = set()

        def progress(*args):
            return DashboardProgress(
                "Test", "A1", 0, frozenset(completed), True,
                all_completed_lesson_ids=frozenset(completed), daily_goal_lessons=2,
            )

        def record(token, result):
            self.assertEqual((token, result.lesson_id), ("fixture", "pl-first"))
            completed.add(result.lesson_id)
            return {"status": "created"}

        with self.authenticate(course="pl"), patch(
            "polskiflow.api_views.load_dashboard_progress", side_effect=progress,
        ), patch("polskiflow.api_views.load_personal_words", return_value=[
            {"id": "test-word", "word": "dom", "translation": "дом", "next_review_date": "2026-01-01"},
        ]), patch("polskiflow.api_views.load_latest_lesson_draft_result", return_value=LessonDraftLoadResult(True)), patch(
            "polskiflow.api_views.tasks", return_value=lessons,
        ), patch("polskiflow.domain.native_lessons.task", return_value=lessons[0]), patch(
            "polskiflow.domain.native_lessons.quiz",
            return_value=[{"prompt": "Kto?", "options": ["Ja", "On"], "correct": 0, "explanation": "Ja."}],
        ), patch("polskiflow.api_views.record_lesson_result_event", side_effect=record), patch(
            "polskiflow.api_views.load_study_rows",
        ) as spanish:
            before = self.spanish_today().json()["data"]["today"]["tasks"]
            self.assertEqual(before[-1]["plan_type"], "dictionary-review")
            self.assertNotIn("activity", before[-1])
            launch = before[0]["activity"]
            self.assertEqual(launch, {"course_id": "pl", "activity_id": "pl-first"})
            result = self.client.post(
                f"/api/v1/courses/{launch['course_id']}/activities/{launch['activity_id']}/answer/",
                '{"position":0,"selected_index":0}', content_type="application/json", **self.bearer,
            )
            self.assertTrue(result.json()["data"]["correct"])
            now = datetime.now(timezone.utc)
            response = self.client.post("/api/v1/me/lesson-results/", json.dumps({
                "lesson_id": launch["activity_id"], "event_id": "3cf8711b-cea8-457b-b999-eccd19e814e0",
                "plan_date": now.date().isoformat(), "completed_at": now.isoformat(),
                "cards_total": 1, "cards_known": 1, "contract_version": "1.0",
            }), content_type="application/json", **self.bearer)
            self.assertEqual(response.status_code, 201)
            after = self.spanish_today().json()["data"]["today"]["tasks"]
            self.assertTrue(after[0]["completed"])
            self.assertEqual(after[1]["activity"], {"course_id": "pl", "activity_id": "pl-next"})
            self.assertFalse(after[1]["completed"])
            spanish.assert_not_called()

    def test_bearer_is_required_before_any_course_data(self):
        self.client.cookies["polskiflow_access_token"] = "cookie"
        with self.authenticate(), patch("polskiflow.api_views.load_study_rows") as rows:
            self.assertEqual(self.client.get(self.endpoint, {"course": "active"}).status_code, 401)
            rows.assert_not_called()
