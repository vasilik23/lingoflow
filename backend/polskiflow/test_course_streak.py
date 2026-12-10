from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.course_progress import spanish_streak
from polskiflow.lesson_draft_store import LessonDraftLoadResult
from polskiflow.progress_store import DashboardProgress
from polskiflow.spanish_interactive import interactive_storage_key
from polskiflow.spanish_pilot import LocalVocab, _owner_key, _write_vocab_local, vocab_storage_key
from polskiflow.spanish_reading import reading_storage_key, _write_local as write_local_reading
from polskiflow.spanish_reading_vocab import reading_vocab_key
from polskiflow.study_review_store import StudyRow


TODAY = date(2026, 12, 10)
DAY = timedelta(days=1)
READING = reading_storage_key("a1-mercado")
DRILL = interactive_storage_key("cafe", "phrase_builder")
REVIEW = reading_vocab_key("a1-mercado", 0)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_ANON_KEY="anon",
)
class CourseStreakTests(TestCase):
    def test_completed_material_and_actual_review_count_once_per_day(self):
        rows = {
            "cafe": StudyRow("cafe", completed_on=TODAY - DAY, last_reviewed_on=TODAY),
            READING: StudyRow(READING, completed_on=TODAY - 3 * DAY),
            DRILL: StudyRow(DRILL, completed_on=TODAY - DAY),
            REVIEW: StudyRow(REVIEW, last_reviewed_on=TODAY, due_on=TODAY + DAY),
        }
        self.assertEqual(spanish_streak(rows, TODAY), {"streak_days": 3, "streak_freeze_used": True})
        # A saved phrase, draft, old or incorrect ID, or future date cannot fill a missed day.
        rows.update({
            "introductions": StudyRow("introductions"),
            "int-not-a-lesson-phrase-builder": StudyRow("int-not-a-lesson-phrase-builder", completed_on=TODAY - 2 * DAY),
            "reading-not-a-text": StudyRow("reading-not-a-text", completed_on=TODAY - 2 * DAY),
            "vocab-cafe-99": StudyRow("vocab-cafe-99", last_reviewed_on=TODAY - 2 * DAY),
            "read-not-a-text": StudyRow("read-not-a-text", completed_on=TODAY - 2 * DAY),
            vocab_storage_key("cafe", 0): StudyRow(vocab_storage_key("cafe", 0), due_on=TODAY),
        })
        rows[READING] = StudyRow(READING, completed_on=TODAY + DAY)
        self.assertEqual(spanish_streak(rows, TODAY), {"streak_days": 2, "streak_freeze_used": False})

    def test_each_spanish_activity_can_start_a_day_by_itself(self):
        for row in (
            StudyRow("cafe", completed_on=TODAY),
            StudyRow(READING, completed_on=TODAY),
            StudyRow(DRILL, completed_on=TODAY),
            StudyRow(REVIEW, last_reviewed_on=TODAY),
        ):
            with self.subTest(activity=row.lesson_id):
                self.assertEqual(spanish_streak({row.lesson_id: row}, TODAY), {
                    "streak_days": 1, "streak_freeze_used": False,
                })

    @override_settings(TIME_ZONE="Europe/Warsaw")
    def test_native_uses_same_local_day_boundary_as_web(self):
        rows = {READING: StudyRow(READING, completed_on=TODAY - 2 * DAY)}
        es = SupabaseUser("owner-1", "learner@example.com", study_language="es")
        with patch("polskiflow.auth.authenticate_access_token", return_value=es), patch(
            "polskiflow.api_views.load_study_rows", return_value=rows,
        ):
            for minute, expected in ((59, False), (0, True)):
                instant = datetime(2026, 12, 9, 22 if minute else 23, minute, tzinfo=timezone.utc)
                with self.subTest(instant=instant), patch("django.utils.timezone.now", return_value=instant):
                    data = self.client.get("/api/v1/me/bootstrap/?course=active",
                                           HTTP_AUTHORIZATION="Bearer fixture").json()["data"]
                    self.assertEqual(data["progress"]["streak_freeze_used"], expected)

    def test_native_and_web_share_account_streak_and_do_not_mix_courses(self):
        owner = "owner-1"
        es = SupabaseUser(owner, "learner@example.com", study_language="es", spanish_level="A2")
        reading = StudyRow(READING, completed_on=TODAY - 2 * DAY)
        rows = {READING: reading, DRILL: StudyRow(DRILL, completed_on=TODAY),
                REVIEW: StudyRow(REVIEW, last_reviewed_on=TODAY, due_on=TODAY + DAY)}
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        native = "/api/v1/me/bootstrap/?course=active"
        bearer = {"HTTP_AUTHORIZATION": "Bearer fixture"}
        with patch("polskiflow.auth.authenticate_access_token", return_value=es) as auth, patch(
            "polskiflow.api_views.load_study_rows", return_value=rows,
        ) as native_rows, patch("polskiflow.study_review_store.load_study_rows", return_value=rows) as web_rows, patch(
            "django.utils.timezone.localdate", return_value=TODAY,
        ), patch("polskiflow.api_views.load_dashboard_progress",
                 return_value=DashboardProgress("Test", "A1", 5, frozenset(), True)) as polish, patch(
            "polskiflow.api_views.load_personal_words", return_value=[],
        ), patch("polskiflow.api_views.load_latest_lesson_draft_result", return_value=LessonDraftLoadResult(True)):
            web = self.client.get(reverse("home"))
            self.assertContains(web, 'data-es-streak>2')
            self.assertContains(web, "Заморозка сохранила серию")
            data = self.client.get(native, **bearer).json()["data"]
            self.assertEqual(data["progress"], {
                "completed_lesson_count": 0, "streak_days": 2, "streak_freeze_used": True,
            })
            native_rows.assert_called_once_with("fixture", owner, "es")
            web_rows.assert_called_once_with("fixture", owner, "es")
            polish.assert_not_called()
            auth.return_value = SupabaseUser(owner, es.email, study_language="pl", spanish_level="A2")
            pl = self.client.get(native, **bearer).json()["data"]
            self.assertEqual((pl["course_id"], pl["progress"]["streak_days"]), ("pl", 5))
            native_rows.assert_called_once()

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=False)
    def test_legacy_browser_only_activity_respects_signed_owner(self):
        es = SupabaseUser("owner-1", "learner@example.com", study_language="es")
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        signed = HttpResponse()
        key = _owner_key(SimpleNamespace(supabase_user=es))
        write_local_reading(signed, key, {READING: TODAY - DAY})
        _write_vocab_local(signed, key, {
            REVIEW: LocalVocab(TODAY + DAY, TODAY),
            vocab_storage_key("cafe", 0): LocalVocab(TODAY, None),
        })
        self.client.cookies.update(signed.cookies)
        with patch("polskiflow.auth.authenticate_access_token", return_value=es) as auth, patch(
            "django.utils.timezone.localdate", return_value=TODAY,
        ):
            self.assertContains(self.client.get(reverse("home")), 'data-es-streak>2')
            auth.return_value = SupabaseUser("owner-2", es.email, study_language="es")
            self.assertContains(self.client.get(reverse("home")), 'data-es-streak>0')
