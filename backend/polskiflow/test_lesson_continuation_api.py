from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.progress_store import LessonCompletionLookup, load_latest_lesson_completion
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_lessons import LESSONS
from polskiflow.spanish_reading import READING_BY_MISSION, reading_storage_key
from polskiflow.study_review_store import StudyRow


@override_settings(SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon")
class LessonContinuationTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}

    def fetch(self, course, lesson, **headers):
        return self.client.get(f"/api/v1/courses/{course}/activities/{lesson}/continuation/", **headers)

    def auth(self, *, level=""):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "learner1", "fixture@example.com", spanish_level=level,
        ))

    def test_requires_bearer_and_valid_course_before_any_progress_query(self):
        self.client.cookies["polskiflow_access_token"] = "cookie"
        with self.auth(), patch("polskiflow.lesson_continuation_api.load_study_rows") as rows:
            self.assertEqual(self.fetch("es", "cafe").status_code, 401)
            self.assertEqual(self.fetch("es", "only-polish", **self.bearer).status_code, 404)
            self.assertEqual(self.fetch("it", "cafe", **self.bearer).status_code, 404)
            rows.assert_not_called()

    def test_spanish_only_uses_own_progress_and_moves_drill_to_reading_to_mission(self):
        with self.auth(level="A2"), patch("polskiflow.lesson_continuation_api.load_study_rows") as store, patch(
            "polskiflow.lesson_continuation_api.load_latest_lesson_completion",
        ) as polish:
            store.return_value = {"cafe": StudyRow("cafe", due_on=date(2026, 12, 19))}
            start = self.fetch("es", "cafe", **self.bearer)
            self.assertEqual(start["Cache-Control"], "private, no-store")
            self.assertEqual(start.json()["data"], {
                "activity": {"course_id": "es", "activity_id": "cafe"},
                "status": "incomplete", "next": None,
            })
            store.assert_called_once_with("owner-token", "learner1", "es")

            done = {"cafe": StudyRow("cafe", completed_on=date(2026, 12, 9))}
            store.return_value = done
            step = self.fetch("es", "cafe", **self.bearer).json()["data"]
            self.assertEqual(step["status"], "completed")
            drill = step["next"]
            self.assertEqual((drill["course_id"], drill["kind"], drill["lesson_id"]), ("es", "drill", "cafe"))
            self.assertEqual(drill["activity_id"], interactive_storage_key("cafe", drill["variant"]))

            done[drill["activity_id"]] = StudyRow(drill["activity_id"], completed_on=date(2026, 12, 9))
            reading_id = READING_BY_MISSION["cafe"]
            reading = self.fetch("es", "cafe", **self.bearer).json()["data"]["next"]
            self.assertEqual((reading["kind"], reading["activity_id"]), ("reading", f"reading-{reading_id}"))

            read_key = reading_storage_key(reading_id)
            done[read_key] = StudyRow(read_key, completed_on=date(2026, 12, 9))
            mission = self.fetch("es", "cafe", **self.bearer).json()["data"]["next"]
            self.assertEqual((mission["kind"], mission["activity_id"]),
                             ("lesson", next(item.id for item in LESSONS if item.level == "A2")))
            polish.assert_not_called()

    def test_missing_progress_is_not_an_incomplete_result(self):
        with self.auth(), patch("polskiflow.lesson_continuation_api.load_study_rows", return_value=None):
            response = self.fetch("es", "cafe", **self.bearer)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("data", response.json())

    def test_polish_uses_same_shape_and_weak_result_repeats_current_lesson(self):
        today = timezone.now().date().isoformat()
        with self.auth(), patch("polskiflow.lesson_continuation_api.task", return_value={"id": "one", "title": "Lekcja"}), patch(
            "polskiflow.lesson_continuation_api.lesson_navigation",
            return_value={"topic_id": "topic", "next_lesson": {"id": "two", "title": "Dalej"}},
        ), patch("polskiflow.lesson_continuation_api.load_latest_lesson_completion") as store:
            store.return_value = LessonCompletionLookup(True)
            self.assertEqual(self.fetch("pl", "one", **self.bearer).json()["data"]["status"], "incomplete")
            for score, next_id, repeat in ((2, "one", True), (4, "two", False)):
                with self.subTest(score=score):
                    store.side_effect = lambda token, owner, lesson: LessonCompletionLookup(
                        True, {"lesson_id": lesson, "plan_date": today, "cards_known": score, "cards_total": 4}
                        if lesson == "one" else None,
                    )
                    data = self.fetch("pl", "one", **self.bearer).json()["data"]
                    self.assertEqual(data["activity"], {"course_id": "pl", "activity_id": "one"})
                    self.assertEqual(data["status"], "completed")
                    self.assertEqual(data["next"]["kind"], "lesson")
                    self.assertEqual((data["next"]["activity_id"], data["next"]["repeat"]), (next_id, repeat))


    def test_polish_store_reads_at_most_one_row_for_exact_owner_and_lesson(self):
        row = {"lesson_id": "quiz", "plan_date": "2026-12-10", "cards_known": 2, "cards_total": 3}
        with patch("polskiflow.progress_store._get_rows", return_value=[row]) as query:
            self.assertEqual(load_latest_lesson_completion("owner-token", "learner1", "quiz").row, row)
        query.assert_called_once_with("lesson_completions", {
            "select": "lesson_id,plan_date,cards_total,cards_known",
            "user_id": "eq.learner1", "lesson_id": "eq.quiz", "order": "plan_date.desc", "limit": "1",
        }, "owner-token")
