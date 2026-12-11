from datetime import date, timedelta
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.fsrs import fsrs_next, schedule_next
from polskiflow.domain.progress import streak_with_weekly_freeze
from polskiflow.domain.sm2 import DEFAULT_SM2_STATE, Sm2State, sm2_next
from polskiflow.progress_store import DashboardProgress


class WeeklyStreakFreezeTests(SimpleTestCase):
    def test_single_missed_day_within_week_is_auto_frozen(self):
        today = date(2026, 12, 9)
        # Active 2, 3, 4 days ago, missed yesterday -> auto-freeze preserves 3-day streak
        dates = [today - timedelta(days=2), today - timedelta(days=3), today - timedelta(days=4)]
        streak, used = streak_with_weekly_freeze(dates, today)
        self.assertEqual(streak, 3)
        self.assertTrue(used)

    def test_internal_single_gap_is_frozen_once_per_7_days(self):
        today = date(2026, 12, 9)
        # Active today, missed yesterday, active 2 and 3 days ago -> 3-day streak with freeze
        dates = [today, today - timedelta(days=2), today - timedelta(days=3)]
        streak, used = streak_with_weekly_freeze(dates, today)
        self.assertEqual(streak, 3)
        self.assertTrue(used)

        # The earlier gap consumed the freeze, so the latest gap starts a new streak.
        dates_two_gaps = [today, today - timedelta(days=2), today - timedelta(days=4)]
        streak2, used2 = streak_with_weekly_freeze(dates_two_gaps, today)
        self.assertEqual(streak2, 1)
        self.assertFalse(used2)

    def test_two_consecutive_missed_days_reset_streak(self):
        today = date(2026, 12, 9)
        dates = [today - timedelta(days=3), today - timedelta(days=4)]
        streak, used = streak_with_weekly_freeze(dates, today)
        self.assertEqual(streak, 0)
        self.assertFalse(used)

    def test_unbroken_streak_does_not_flag_freeze(self):
        today = date(2026, 12, 9)
        dates = [today, today - timedelta(days=1), today - timedelta(days=2)]
        streak, used = streak_with_weekly_freeze(dates, today)
        self.assertEqual(streak, 3)
        self.assertFalse(used)


class FsrsSchedulerTests(SimpleTestCase):
    def test_fsrs_first_review_and_growth_curves(self):
        today = date(2026, 12, 9)
        good1 = fsrs_next(DEFAULT_SM2_STATE, "good", today)
        easy1 = fsrs_next(DEFAULT_SM2_STATE, "easy", today)
        again1 = fsrs_next(DEFAULT_SM2_STATE, "again", today)

        self.assertEqual(again1.repetitions, 0)
        self.assertEqual(again1.interval_days, 1)
        self.assertEqual(good1.repetitions, 1)
        self.assertGreaterEqual(good1.interval_days, 2)
        self.assertGreater(easy1.interval_days, good1.interval_days)

        # Second good review grows interval smoothly
        good2 = fsrs_next(good1, "good", good1.next_review_date)
        self.assertEqual(good2.repetitions, 2)
        self.assertGreater(good2.interval_days, good1.interval_days)

        # Lapse contracts stability and resets repetitions
        lapsed = fsrs_next(good2, "again", good2.next_review_date)
        self.assertEqual(lapsed.repetitions, 0)
        self.assertLess(lapsed.interval_days, good2.interval_days)

    def test_fsrs_uses_elapsed_time_and_never_exceeds_one_year(self):
        today = date(2026, 12, 9)
        state = Sm2State(ease_factor=2.5, interval_days=6, repetitions=2)
        early = fsrs_next(state, "good", today, last_review=today - timedelta(days=1))
        late = fsrs_next(state, "good", today, last_review=today - timedelta(days=12))
        self.assertGreater(late.interval_days, early.interval_days)
        self.assertEqual(fsrs_next(Sm2State(2.5, 365, 20), "easy", today).interval_days, 365)

    def test_schedule_next_respects_feature_flag(self):
        today = date(2026, 12, 9)
        state = Sm2State(ease_factor=2.5, interval_days=6, repetitions=2)
        with override_settings(FSRS_SCHEDULER_ENABLED=False):
            self.assertEqual(schedule_next(state, "good", today), sm2_next(state, "good", today))
        with override_settings(FSRS_SCHEDULER_ENABLED=True):
            self.assertEqual(schedule_next(state, "good", today), fsrs_next(state, "good", today))


class StreakFreezeTodayUiTests(TestCase):
    def test_today_shows_freeze_badge_only_when_freeze_used(self):
        self.client.cookies[ACCESS_COOKIE] = "token-freeze"
        user = SupabaseUser("u-freeze", "freeze@example.com", study_language="pl")
        dash_frozen = DashboardProgress("Learner", "A1", 5, frozenset(), True, streak_freeze_used=True)
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.auth_views.load_dashboard_progress", return_value=dash_frozen),
            patch("polskiflow.auth_views.load_personal_words", return_value=[]),
            patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None),
            patch("polskiflow.auth_views.load_mistakes", return_value=[]),
        ):
            res = self.client.get("/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-streak-freeze")


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
    SPANISH_SPACED_REVIEW_ENABLED=True,
)
class WaveTwoSpanishFlowTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "spanish-test"
        auth = patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "learner-a", "learner-a@example.test", study_language="es",
        ))
        self.authenticate = auth.start()
        self.addCleanup(auth.stop)

    def test_glossary_save_review_and_mastery(self):
        from django.urls import reverse

        reading = "a1-en-el-cafe"
        base = reverse("spanish-reading-detail", args=[reading])
        save = reverse("spanish-reading-vocab-save", args=[reading, 0])
        review = reverse("spanish-reading-vocab-review", args=[reading, 0])
        start = date(2026, 12, 10)
        self.assertContains(self.client.get(base), save)
        self.assertEqual(self.client.get(save).status_code, 405)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=start):
            self.assertRedirects(self.client.post(save, {"saved": "1"}), base + "?vocab=1#spanish-reading-text",
                                 fetch_redirect_response=False)
            self.assertContains(self.client.get("/practice/?view=reviews"), review)
            self.assertContains(self.client.get("/"), 'data-mastered-reading-words>Освоено слов: 0')
        for days in (1, 4):
            with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=start + timedelta(days=days)):
                self.assertContains(self.client.get(review), 'value="review_recalled"')
                self.assertRedirects(self.client.post(review, {"action": "review_recalled"}), "/practice/?view=reviews",
                                     fetch_redirect_response=False)
                if days == 4:
                    self.assertContains(self.client.get("/"), 'data-mastered-reading-words>Освоено слов: 1')
        self.authenticate.return_value = SupabaseUser("learner-b", "learner-b@example.test", study_language="es")
        self.assertRedirects(self.client.get(review), "/practice/?view=reviews", fetch_redirect_response=False)

    def test_spanish_a1_checkpoint_reports_score_and_remembers_owner_badge(self):
        from django.urls import reverse
        from polskiflow.unit_checkpoints import course_units

        units = course_units("es", "A1")
        self.assertEqual([len(unit.members) for unit in units], [4, 4, 4])
        first = reverse("unit-checkpoint", args=["es", "a1", units[0].key])
        page = self.client.get(first)
        self.assertEqual(page.status_code, 200)
        answers = {item["key"]: item["correct"] for item in page.context["questions"]}
        self.assertFalse(self.client.post(first, {}).context["passed"])
        self.assertTrue(self.client.post(first, answers).context["passed"])
        self.assertContains(self.client.get("/learn/?level=A1"), "data-unit-mastered")
        self.authenticate.return_value = SupabaseUser("learner-b", "learner-b@example.test", study_language="es")
        self.assertNotContains(self.client.get("/learn/?level=A1"), "data-unit-mastered")
