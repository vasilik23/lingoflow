from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.b1_exam_prep import (
    attach_b1_mock_trends,
    build_b1_exam_prep,
    build_b1_module_results,
    overlay_latest_b1_mock,
)
from polskiflow.progress_store import DashboardProgress


class B1ExamPrepDomainTests(SimpleTestCase):
    def test_module_results_use_only_measured_b1_reading_and_grammar(self):
        results = build_b1_module_results(
            (
                {"lesson_id": "b1-topic-grammar", "cards_known": 4, "cards_total": 5},
                {"lesson_id": "b1-topic-reading-check", "cards_known": 3, "cards_total": 5},
                {"lesson_id": "a2-topic-grammar", "cards_known": 5, "cards_total": 5},
            ),
            [
                {"id": "b1-topic-grammar", "kind": "grammar", "level": "B1"},
                {"id": "b1-topic-reading-check", "kind": "quiz", "level": "B1"},
                {"id": "a2-topic-grammar", "kind": "grammar", "level": "A2"},
            ],
        )

        by_id = {item["id"]: item for item in results}
        self.assertEqual(by_id["grammar"]["percent"], 80)
        self.assertEqual(by_id["reading"]["percent"], 60)
        self.assertEqual(by_id["listening"]["status"], "unmeasured")
        self.assertIsNone(by_id["writing"]["percent"])

    def test_plan_matches_official_structure_and_daily_budget(self):
        plan = build_b1_exam_prep(date(2026, 9, 28))

        self.assertEqual(plan["countdown"]["days_remaining"], 19)
        self.assertEqual(plan["daily_minutes"], 15)
        self.assertEqual(len(plan["daily_plan"]), 3)
        self.assertEqual(len(plan["modules"]), 5)
        self.assertEqual(plan["pass_percent"], 50)
        self.assertEqual(plan["written_minutes"], 190)
        self.assertEqual(
            [module["duration_minutes"] for module in plan["modules"]],
            [25, 45, 45, 75, 15],
        )

    def test_plan_prioritises_only_a_measured_module_below_seventy_percent(self):
        results = build_b1_module_results(
            (
                {"lesson_id": "b1-grammar", "cards_known": 8, "cards_total": 10},
                {"lesson_id": "b1-reading-check", "cards_known": 3, "cards_total": 5},
            ),
            [
                {"id": "b1-grammar", "kind": "grammar", "level": "B1"},
                {"id": "b1-reading-check", "kind": "quiz", "level": "B1"},
            ],
        )

        plan = build_b1_exam_prep(date(2026, 9, 28), results)

        self.assertEqual(plan["focus"]["id"], "reading")
        self.assertEqual(plan["daily_plan"][0]["module_id"], "reading")
        self.assertEqual(
            plan["daily_plan"][0]["focus_reason"],
            "Последние тренировки: 60% — стоит закрепить",
        )
        self.assertEqual(len(plan["daily_plan"]), 3)
        self.assertEqual(plan["daily_minutes"], 15)

    def test_plan_does_not_invent_focus_for_unmeasured_or_strong_modules(self):
        plan = build_b1_exam_prep(
            date(2026, 9, 28),
            (
                {"id": "grammar", "status": "measured", "percent": 80},
                {"id": "writing", "status": "unmeasured", "percent": None},
            ),
        )

        self.assertIsNone(plan["focus"])
        self.assertFalse(any(item.get("is_focus") for item in plan["daily_plan"]))

    def test_countdown_handles_exam_day_and_published_sessions(self):
        exam_day = build_b1_exam_prep(date(2026, 10, 17))["countdown"]
        next_year = build_b1_exam_prep(date(2026, 12, 7))["countdown"]
        after_schedule = build_b1_exam_prep(date(2027, 11, 29))["countdown"]

        self.assertEqual(exam_day["days_remaining"], 0)
        self.assertEqual(exam_day["label"], "Экзамен начинается сегодня")
        self.assertTrue(next_year["available"])
        self.assertEqual(next_year["starts_on"], date(2027, 2, 6))
        self.assertFalse(after_schedule["available"])

    def test_latest_mock_replaces_only_three_objective_modules(self):
        base = build_b1_module_results((), [])
        results = overlay_latest_b1_mock(base, {
            "listening_correct": 1, "reading_correct": 2, "grammar_correct": 1,
        })
        by_id = {item["id"]: item for item in results}

        self.assertEqual(by_id["listening"]["percent"], 50)
        self.assertEqual(by_id["reading"]["percent"], 100)
        self.assertEqual(by_id["grammar"]["percent"], 33)
        self.assertEqual(by_id["grammar"]["source"], "mock")
        self.assertEqual(by_id["writing"]["status"], "unmeasured")
        plan = build_b1_exam_prep(date(2026, 9, 28), results)
        self.assertEqual(plan["focus"]["id"], "grammar")
        self.assertEqual(
            plan["daily_plan"][0]["focus_reason"],
            "Последний мини‑модуль: 33% — стоит закрепить",
        )

    def test_invalid_mock_does_not_replace_lesson_results(self):
        base = build_b1_module_results((), [])
        self.assertEqual(
            overlay_latest_b1_mock(base, {"listening_correct": 9}), base
        )

    def test_recommendation_requires_three_attempts_and_uses_at_most_five(self):
        attempt = {"listening_correct": 2, "reading_correct": 2, "grammar_correct": 0}
        base = overlay_latest_b1_mock(build_b1_module_results((), []), attempt)
        for count in (1, 2):
            results = attach_b1_mock_trends(base, [attempt] * count)
            self.assertIsNone(build_b1_exam_prep(date(2026, 9, 28), results)["focus"])
        good = {**attempt, "grammar_correct": 3}
        results = attach_b1_mock_trends(base, [good, attempt, attempt, good, attempt, good])
        grammar = next(item for item in results if item["id"] == "grammar")
        self.assertEqual(grammar["recommendation"], {"attempts": 5, "percent": 40})
        plan = build_b1_exam_prep(date(2026, 9, 28), results)
        self.assertEqual(plan["focus"]["id"], "grammar")
        self.assertEqual(plan["focus"]["percent"], 40)

    def test_mock_trends_compare_two_newest_points_per_checked_module(self):
        base = overlay_latest_b1_mock(build_b1_module_results((), []), {
            "listening_correct": 2, "reading_correct": 1, "grammar_correct": 2,
        })
        results = attach_b1_mock_trends(base, [
            {"listening_correct": 2, "reading_correct": 1, "grammar_correct": 2},
            {"listening_correct": 1, "reading_correct": 2, "grammar_correct": 2},
        ])
        by_id = {item["id"]: item for item in results}

        self.assertEqual(by_id["listening"]["trend"], {
            "status": "improved", "current_percent": 100,
            "previous_percent": 50, "delta": 50,
            "label": "+50 п.п. к предыдущей попытке",
        })
        self.assertEqual(by_id["reading"]["trend"]["status"], "declined")
        self.assertEqual(by_id["reading"]["trend"]["label"], "-50 п.п. к предыдущей попытке")
        self.assertEqual(by_id["grammar"]["trend"]["status"], "stable")
        self.assertEqual(by_id["writing"]["trend"]["status"], "unmeasured")
        self.assertEqual(by_id["speaking"]["trend"]["status"], "unmeasured")

    def test_mock_trends_label_first_point_and_skip_invalid_rows(self):
        results = attach_b1_mock_trends(build_b1_module_results((), []), [
            {"listening_correct": 9, "reading_correct": 1, "grammar_correct": 1},
        ])
        by_id = {item["id"]: item for item in results}

        self.assertEqual(by_id["listening"]["trend"]["status"], "empty")
        self.assertEqual(by_id["reading"]["trend"]["status"], "first")
        self.assertEqual(by_id["reading"]["trend"]["label"], "Первая точка динамики")


class B1ExamPrepViewTests(TestCase):
    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_entry_has_three_choices_and_collapsed_support_sections(self, progress, attempts):
        progress.return_value = DashboardProgress("Learner", "B1", 0, frozenset(), True)
        response = self.client.get("/exam/b1/")
        self.assertContains(response, 'class="card b1-entry-action"', count=3)
        self.assertContains(response, 'href="?mode=today#exam-today-title"')
        self.assertContains(response, 'href="?mode=skill#exam-skills-title"')
        self.assertContains(response, 'href="/exam/b1/run/"')
        self.assertContains(response, '<details class="card content-tools exam-utility">', count=2)
        self.assertContains(response, 'href="/exam/b1/" aria-current="page"')
        self.assertContains(response, 'id="exam-results-title"')
        self.assertContains(response, 'class="compact-button secondary-link exam-history-action" href="/history/?view=exam#b1-run-history"')
        self.assertContains(response, 'id="exam-preference"')
        self.assertNotContains(response, 'name="polish_exam_goal"')
        self.assertContains(response, 'href="/settings/#exam-preference"')
        self.assertContains(self.client.get("/settings/"), 'role="switch" aria-checked="true" name="polish_exam_goal" value="off"')
        self.assertLess(response.content.index(b'id="exam-preference"'),
                        response.content.index(b'class="b1-entry-grid"'))
        self.assertLess(response.content.index(b'id="exam-preference"'),
                        response.content.index(b'id="exam-results-title"'))
        self.assertNotContains(response, 'id="exam-preference-title"')
        self.assertNotContains(response, 'class="exam-daily-list"')
        self.assertNotContains(response, 'class="b1-skill-grid"')
        self.assertContains(response, 'href="/exam/b1/mock/"')
        self.assertContains(response, 'письмо и речь не получают автоматического балла')
        invalid = self.client.get("/exam/b1/?mode=exam")
        self.assertEqual(invalid.context["b1_mode"], "")

    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[
        {"listening_correct": 2, "reading_correct": 1, "grammar_correct": 3},
    ])
    @patch("polskiflow.auth_views.load_dashboard_progress", return_value=DashboardProgress(
        "Learner", "B1", 0, frozenset(), True,
    ))
    def test_module_results_are_closed_unless_opened_from_today(self, progress, attempts):
        panel = '<details class="card content-tools exam-utility exam-results-panel"'
        for path, is_open in (("/exam/b1/", False), ("/exam/b1/?mode=skill", False),
                              ("/exam/b1/?results=1", True)):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertContains(page, panel + (" open>" if is_open else ">"), count=1)
                self.assertContains(page, 'aria-valuenow="100"')
                self.assertContains(page, 'href="/history/?view=exam#b1-run-history"')

    def test_exam_preference_shows_off_state_and_save_error(self):
        with patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "user-123", "learner@example.com", polish_exam_goal=False,
        )):
            response = self.client.get("/settings/?exam_goal_error=1")
        self.assertContains(response, 'role="switch" aria-checked="false" name="polish_exam_goal" value="on"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, "Не удалось сохранить настройки.")
        self.assertContains(response, "Рекомендации B1 в плане на сегодня")

    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_skill_entry_routes_to_all_five_skills_and_keeps_timed_option(self, progress, attempts):
        progress.return_value = DashboardProgress("Learner", "B1", 0, frozenset(), True)
        response = self.client.get("/exam/b1/?mode=skill")
        self.assertEqual(response.context["b1_mode"], "skill")
        self.assertContains(response, 'class="card b1-skill-link"', count=5)
        self.assertNotContains(response, 'class="exam-daily-list"')
        self.assertContains(response, 'href="/exam/b1/simulation/"')
        self.assertContains(response, 'href="?mode=skill#exam-skills-title" aria-current="page"')
        self.assertContains(response, 'href="/writing/?level=B1"')

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("user-123", "learner@example.com", polish_exam_goal=True),
        )
        auth.start()
        self.addCleanup(auth.stop)

    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[])
    @patch("polskiflow.auth_views.tasks", return_value=[
        {"id": "b1-topic-grammar", "kind": "grammar", "level": "B1"},
    ])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    @patch("polskiflow.auth_views.timezone.localdate", return_value=date(2026, 9, 28))
    def test_exam_page_presents_modules_plan_and_measured_results(self, _localdate, progress, _tasks, _mock_attempts):
        progress.return_value = DashboardProgress(
            display_name="Anna", level="B1", streak_days=2,
            completed_lesson_ids=frozenset(), available=True,
            recent_completion_results=({"lesson_id": "b1-topic-grammar", "cards_known": 4, "cards_total": 5},),
        )
        response = self.client.get("/exam/b1/?mode=today")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "До экзамена осталось 19 дней")
        self.assertContains(response, "15 минут подготовки")
        self.assertContains(response, 'class="card exam-module-card', count=5)
        self.assertContains(response, "Rozumienie ze słuchu")
        self.assertContains(response, "Poprawność gramatyczna")
        self.assertContains(response, "минимум 50% в каждом модуле")
        self.assertContains(response, "certyfikatpolski.pl")
        self.assertContains(response, "Официальные даты")
        self.assertContains(response, "Тренировать навык")
        self.assertContains(response, "Результаты по модулям")
        self.assertContains(response, "80%")
        self.assertContains(response, "Пока без автоматического балла")
        self.assertContains(response, "не прогноз экзамена")

    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[])
    @patch("polskiflow.auth_views.tasks", return_value=[
        {"id": "b1-topic-reading-check", "kind": "quiz", "level": "B1"},
    ])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_exam_page_explains_measured_weak_module_focus(self, progress, _tasks, _mock_attempts):
        progress.return_value = DashboardProgress(
            display_name="Anna", level="B1", streak_days=2,
            completed_lesson_ids=frozenset(), available=True,
            recent_completion_results=(
                {"lesson_id": "b1-topic-reading-check", "cards_known": 3, "cards_total": 5},
            ),
        )

        response = self.client.get("/exam/b1/?mode=today")

        self.assertContains(response, "фокус дня")
        self.assertContains(response, "Последние тренировки: 60% — стоит закрепить")
        self.assertContains(response, "все 5 модулей в недельной ротации")

    @patch("polskiflow.auth_views.load_b1_mock_attempts", return_value=[{
        "listening_correct": 1, "reading_correct": 2, "grammar_correct": 1,
    }, {
        "listening_correct": 0, "reading_correct": 1, "grammar_correct": 2,
    }])
    @patch("polskiflow.auth_views.tasks", return_value=[])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_exam_page_uses_latest_mock_for_results_and_focus(self, progress, _tasks, attempts):
        progress.return_value = DashboardProgress(
            display_name="Anna", level="B1", streak_days=2,
            completed_lesson_ids=frozenset(), available=True,
        )

        response = self.client.get("/exam/b1/")

        attempts.assert_called_once_with("access", "user-123", limit=8)
        self.assertContains(response, "Последний мини‑модуль · 1 из 3")
        self.assertIsNone(response.context["exam_prep"]["focus"])
        self.assertContains(response, "до трёх попыток мини‑модуль не меняет приоритет")
        self.assertContains(response, "+50 п.п. к предыдущей попытке")
        self.assertContains(response, "-34 п.п. к предыдущей попытке")
        self.assertContains(response, "Для письма и говорения числовая динамика не создаётся")
        self.assertContains(response, "обычные уроки не смешиваются с ней")

    def test_guest_is_redirected_to_login_with_return_path(self):
        self.client.cookies.clear()

        self.assertRedirects(
            self.client.get("/exam/b1/"),
            "/login/?next=%2Fexam%2Fb1%2F",
            fetch_redirect_response=False,
        )

    def _dashboard(self, level):
        return DashboardProgress(
            display_name="Anna",
            level=level,
            streak_days=2,
            completed_lesson_ids=frozenset(),
            available=True,
            daily_goal_lessons=2,
        )

    def test_home_promotes_exam_plan_for_b1_only(self):
        with patch(
            "polskiflow.auth_views.load_dashboard_progress",
            return_value=self._dashboard("B1"),
        ), patch("polskiflow.auth_views.load_personal_words", return_value=[]), patch(
            "polskiflow.auth_views.load_latest_lesson_draft", return_value=None
        ), patch(
            "polskiflow.auth_views.timezone.localdate", return_value=date(2026, 9, 28)
        ):
            b1_response = self.client.get("/")

        with patch(
            "polskiflow.auth_views.load_dashboard_progress",
            return_value=self._dashboard("A2"),
        ), patch("polskiflow.auth_views.load_personal_words", return_value=[]), patch(
            "polskiflow.auth_views.load_latest_lesson_draft", return_value=None
        ):
            a2_response = self.client.get("/")

        self.assertContains(b1_response, "Подготовка к B1")
        self.assertContains(b1_response, 'href="/exam/b1/"')
        self.assertContains(b1_response, 'href="/exam/b1/mock/"')
        self.assertContains(b1_response, 'Пробный мини‑модуль')
        self.assertNotContains(a2_response, 'href="/exam/b1/mock/"')
        self.assertNotContains(a2_response, 'class="muted today-exam-link"')

    @patch("polskiflow.auth_views.tasks", return_value=[
        {"id": "b1-reading-check", "kind": "quiz", "level": "B1", "minutes": 5},
    ])
    @patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None)
    @patch("polskiflow.auth_views.load_personal_words", return_value=[])
    @patch("polskiflow.auth_views.load_dashboard_progress")
    def test_home_explains_b1_focus_without_calling_it_exam_readiness(
        self, progress, _words, _draft, _tasks
    ):
        progress.return_value = DashboardProgress(
            display_name="Anna", level="B1", streak_days=2,
            completed_lesson_ids=frozenset(), available=True,
            recent_completion_results=(
                {"lesson_id": "b1-reading-check", "cards_known": 3, "cards_total": 5},
            ),
        )

        response = self.client.get("/")

        self.assertEqual(response.context['b1_exam_prep']['focus']['percent'], 60)
        self.assertContains(response, 'href="/exam/b1/"')
        self.assertNotContains(response, "Фокус:")
        self.assertNotContains(response, "готовность 60%")
