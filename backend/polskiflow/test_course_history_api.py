from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from polskiflow.auth import SupabaseUser
from polskiflow.domain.course_progress import spanish_progress_summary
from polskiflow.progress_store import CompletionHistoryPage
from polskiflow.spanish_interactive import KINDS, interactive_storage_key
from polskiflow.spanish_lessons import LESSONS
from polskiflow.spanish_pilot import vocab_storage_key
from polskiflow.spanish_reading import READINGS, reading_storage_key
from polskiflow.study_review_store import StudyRow


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="anon",
)
class CourseHistoryTests(TestCase):
    bearer = {"HTTP_AUTHORIZATION": "Bearer owner-token"}
    owner = ("owner-token", "learner1", "es")

    def auth(self, course="es"):
        return patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            self.owner[1], "fixture@example.com", study_language=course, spanish_level="A2",
        ))

    def load(self, course="active", period="30", page=1, **headers):
        return self.client.get(f"/api/v1/courses/{course}/history/", {"period": period, "page": page}, **headers)

    def test_spanish_history_agrees_with_progress_and_never_treats_saved_words_as_lessons(self):
        day = timezone.localdate()
        keys = {
            "cafe": StudyRow("cafe", completed_on=day),
            "old": StudyRow("old", completed_on=day),
            "a1-family": StudyRow("a1-family", completed_on=day - timedelta(days=7)),
            "shopping": StudyRow("shopping", due_on=day),
        }
        drill = interactive_storage_key("cafe", "phrase_builder")
        reading = reading_storage_key(READINGS[0].id)
        word = vocab_storage_key("cafe", 0)
        keys.update({key: StudyRow(key, completed_on=day - timedelta(days=6)) for key in (drill, reading, word)})
        with self.auth(), patch("polskiflow.course_history_api.load_study_rows", return_value=keys) as store, patch(
            "polskiflow.course_history_api.load_completion_history",
        ) as pl:
            response = self.load(period="7", **self.bearer)
            self.assertIn("no-store", response["Cache-Control"])
            data = response.json()["data"]
            self.assertEqual(data["course_id"], "es")
            self.assertEqual([x["activity_id"] for x in data["completions"]], ["cafe", drill, reading])
            self.assertEqual([x["kind"] for x in data["completions"]], ["lesson", "phrase_builder", "reading"])
            self.assertTrue(all(x["title"] and x["score"] is None for x in data["completions"]))
            store.assert_called_once_with(*self.owner)
            everything = self.load(period="all", **self.bearer).json()["data"]["completions"]
            summary = spanish_progress_summary(keys)
            self.assertEqual(len(everything), sum(summary.values()))
            pl.assert_not_called()

    def test_pagination_is_deterministic_with_same_day_completions(self):
        day = timezone.localdate()
        identifiers = [lesson.id for lesson in LESSONS]
        identifiers.extend(interactive_storage_key(lesson.id, kind)
                           for lesson in LESSONS for kind, _, build in KINDS if build(lesson))
        identifiers.extend(reading_storage_key(reading.id) for reading in READINGS)
        rows = {key: StudyRow(key, completed_on=day) for key in reversed(identifiers)}
        with self.auth(), patch("polskiflow.course_history_api.load_study_rows", return_value=rows):
            first = self.load("es", "all", 1, **self.bearer).json()["data"]
            second = self.load("es", "all", 2, **self.bearer).json()["data"]
            self.assertEqual(len(first["completions"]), 50)
            self.assertTrue(first["has_next"])
            self.assertTrue(second["has_previous"])
            self.assertEqual([x["activity_id"] for x in first["completions"] + second["completions"]], sorted(identifiers)[:100])

    def test_spanish_browser_history_links_completed_activities_without_polish_fallback(self):
        day = timezone.localdate()
        reading = reading_storage_key(READINGS[0].id)
        drill = interactive_storage_key("cafe", "phrase_builder")
        word = vocab_storage_key("cafe", 0)
        rows = {key: StudyRow(key, completed_on=day) for key in ("cafe", reading, drill, word)}
        rows["a1-family"] = StudyRow("a1-family", completed_on=day - timedelta(days=8))
        self.client.cookies["polskiflow_access_token"] = self.owner[0]
        with self.auth(), patch("polskiflow.study_review_store.load_study_rows", return_value=rows) as store, patch(
            "polskiflow.history_views.load_completion_history",
        ) as pl:
            response = self.client.get("/history/?period=7&view=exam")
            self.assertTemplateUsed(response, "spanish_history.html")
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertContains(response, f'datetime="{day.isoformat()}"', count=3)
            self.assertContains(response, 'href="/pilot/es/a1/cafe/"')
            self.assertContains(response, f'href="/learn/es/reading/{READINGS[0].id}/"')
            self.assertContains(response, 'href="/practice/es/interactive/cafe/')
            store.assert_called_once_with(*self.owner)
            store.return_value = None
            unavailable = self.client.get("/history/")
            self.assertFalse(unavailable.context["available"])
            pl.assert_not_called()

    def test_polish_uses_existing_store_and_keeps_real_scores(self):
        raw = {"lesson_id": "former-lesson", "plan_date": "2026-12-10", "cards_known": 2, "cards_total": 3}
        with self.auth("pl"), patch("polskiflow.course_history_api.load_study_rows") as es, patch(
            "polskiflow.course_history_api.load_completion_history",
            return_value=CompletionHistoryPage((raw,), True, True, False, 2),
        ) as history:
            data = self.load(period="90", page=2, **self.bearer).json()["data"]
            self.assertEqual(data["course_id"], "pl")
            self.assertEqual(data["completions"][0]["score"], {"known": 2, "total": 3})
            self.assertTrue(data["has_previous"])
            history.assert_called_once_with(*self.owner[:2], page=2, page_size=50, days=90)
            es.assert_not_called()

    def test_never_falls_back_to_polish_on_store_failure_and_rejects_bad_filters(self):
        self.client.cookies["polskiflow_access_token"] = "browser-only"
        with self.auth(), patch("polskiflow.course_history_api.load_study_rows", return_value=None) as es, patch(
            "polskiflow.course_history_api.load_completion_history",
        ) as pl:
            self.assertEqual(self.load().status_code, 401)
            self.assertEqual(self.load("active", "invalid", **self.bearer).status_code, 400)
            self.assertEqual(self.load("active", page=0, **self.bearer).status_code, 400)
            self.assertEqual(self.load("it", **self.bearer).status_code, 404)
            es.assert_not_called()
            self.assertEqual(self.load(**self.bearer).status_code, 503)
            pl.assert_not_called()
