from unittest.mock import patch
from types import SimpleNamespace

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.diagnostic import CHECK_TASKS, score_checked_tasks, score_diagnostic


def correct_checked_answers():
    return {task["key"]: task["answer"] for task in CHECK_TASKS}


def diagnostic_post(**overrides):
    answers = {
        "reception": "3",
        "production": "2",
        "interaction": "3",
        "mediation": "2",
        **correct_checked_answers(),
    }
    answers.update(overrides)
    return answers


class DiagnosticScoringTests(TestCase):
    def test_recommendation_is_capped_one_step_above_weakest_mode(self):
        result = score_diagnostic(
            {
                "reception": "5",
                "production": "0",
                "interaction": "5",
                "mediation": "5",
            }
        )

        self.assertEqual(result.level, "A2")
        self.assertEqual(result.focus_modes, ("Продукция", "Восприятие"))
        self.assertIn("самый слабый режим: A1", result.calculation)

    def test_balanced_answers_use_average_rounded_down(self):
        result = score_diagnostic(
            {
                "reception": "3",
                "production": "2",
                "interaction": "3",
                "mediation": "2",
            }
        )

        self.assertEqual(result.level, "B1")
        self.assertEqual(result.focus_modes, ("Продукция", "Медиация"))

    def test_all_four_valid_answers_are_required(self):
        with self.assertRaisesMessage(ValueError, "все четыре режима"):
            score_diagnostic(
                {"reception": "1", "production": "1", "interaction": "1"}
            )

    def test_unknown_level_is_rejected(self):
        with self.assertRaisesMessage(ValueError, "предложенных уровней"):
            score_diagnostic(
                {
                    "reception": "6",
                    "production": "1",
                    "interaction": "1",
                    "mediation": "1",
                }
            )

    def test_checked_tasks_use_visible_bands_and_are_capped_at_b2(self):
        perfect = score_checked_tasks(correct_checked_answers())
        mixed_answers = correct_checked_answers()
        for task in (CHECK_TASKS[3], CHECK_TASKS[5], CHECK_TASKS[6]):
            mixed_answers[task["key"]] = next(
                value for value, _label in task["options"] if value != task["answer"]
            )
        mixed = score_checked_tasks(mixed_answers)

        self.assertEqual(perfect.level, "B2")
        self.assertEqual(perfect.correct, 8)
        self.assertIn("7–8 → B2", perfect.calculation)
        self.assertEqual(mixed.level, "B1")
        self.assertEqual(mixed.correct, 5)

    def test_advanced_answers_do_not_hide_gaps_in_foundational_tasks(self):
        answers = correct_checked_answers()
        for task in CHECK_TASKS[:3]:
            answers[task["key"]] = next(
                value for value, _label in task["options"] if value != task["answer"]
            )

        result = score_checked_tasks(answers)

        self.assertEqual(result.correct, 5)
        self.assertEqual(result.level, "A2")
        self.assertIn("В базовой части: 1 из 4", result.calculation)
        self.assertIn("не менее 3 верных", result.calculation)

    def test_checked_tasks_report_each_observed_mode_separately(self):
        answers = correct_checked_answers()
        for task in (CHECK_TASKS[0], CHECK_TASKS[6]):
            answers[task["key"]] = next(
                value for value, _label in task["options"] if value != task["answer"]
            )

        result = score_checked_tasks(answers)

        self.assertEqual(
            result.mode_scores,
            (
                ("Восприятие", 1, 2),
                ("Языковая форма", 2, 2),
                ("Взаимодействие", 1, 2),
                ("Медиация", 2, 2),
            ),
        )

    def test_checked_tasks_require_every_known_answer(self):
        answers = correct_checked_answers()
        answers.pop("check_8")
        with self.assertRaisesMessage(ValueError, "все восемь"):
            score_checked_tasks(answers)

        answers = correct_checked_answers()
        answers["check_1"] = "unknown"
        with self.assertRaisesMessage(ValueError, "предложенных вариантов"):
            score_checked_tasks(answers)


class DiagnosticViewTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("user-123", "learner@example.com"),
        )
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)

    def test_both_parts_remain_in_the_same_form_without_javascript(self):
        page = self.client.get("/diagnostic/")
        self.assertContains(page, 'data-diagnostic-switch hidden')
        self.assertContains(page, 'data-diagnostic-next hidden')
        self.assertContains(page, 'data-diagnostic-stage="self" aria-labelledby=')
        self.assertContains(page, 'data-diagnostic-stage="checks" aria-labelledby=')
        self.assertContains(page, 'diagnostic-stages.js')
        html = page.content.decode()
        first, second = html.index('data-diagnostic-stage="self"'), html.index('data-diagnostic-stage="checks"')
        self.assertLess(first, html.index('name="mediation"'))
        self.assertLess(html.index('name="mediation"'), second)
        self.assertLess(second, html.index('name="check_8"'))

    def test_recommendation_actions_come_before_collapsed_breakdown(self):
        page = self.client.post("/diagnostic/", diagnostic_post())
        self.assertContains(page, 'class="diagnostic-result-details"', count=2)
        self.assertNotContains(page, 'class="diagnostic-result-details" open')
        html = page.content.decode()
        self.assertLess(html.index('value="apply-level"'), html.index('class="diagnostic-result-details"'))
        self.assertContains(page, "Твоя карта навыков")

    def test_page_is_discoverable_from_practice_hub_and_describes_limitations(self):
        practice = self.client.get("/practice/")
        page = self.client.get("/diagnostic/")

        self.assertContains(practice, 'href="/diagnostic/"')
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Предварительная диагностика")
        self.assertContains(page, "не тест уровня, экзамен или сертификат")
        self.assertContains(page, 'name="reception"')
        self.assertContains(page, 'name="production"')
        self.assertContains(page, 'name="interaction"')
        self.assertContains(page, 'name="mediation"')
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertContains(page, "понимаю длинную сложную речь")
        self.assertContains(page, "точно и гибко строю сложное")
        self.assertContains(page, "гибко веду сложное общение")
        self.assertContains(page, "перестраиваю сложную информацию")
        self.assertContains(page, "Короткая проверяемая проба")
        self.assertContains(page, 'name="check_1"', count=3)
        self.assertContains(page, 'name="check_8"', count=3)
        self.assertContains(page, "Они оцениваются отдельно от самооценки")

    def test_post_returns_transparent_preliminary_recommendation(self):
        response = self.client.post(
            "/diagnostic/",
            diagnostic_post(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Начни с B1")
        self.assertContains(response, "самооценка <strong>B1</strong>")
        self.assertContains(response, "короткая проверяемая проба <strong>B2</strong>")
        self.assertContains(response, "Короткая проверяемая проба: 8 из 8")
        self.assertContains(response, "Результат проверяемой пробы по режимам")
        self.assertContains(response, "2 из 2", count=4)
        self.assertContains(response, "0–2 → A1, 3–4 → A2, 5–6 → B1, 7–8 → B2")
        self.assertContains(response, "Продукция, Медиация")
        self.assertContains(response, "Среднее с округлением вниз: B1")
        self.assertContains(response, "Ответы не сохраняются")
        self.assertContains(response, 'name="action" value="apply-level"')
        self.assertContains(response, 'name="recommended_level" value="B1"')
        self.assertContains(response, 'href="/course/?level=B1"')

    @patch("polskiflow.diagnostic_views.save_profile_settings", return_value=True)
    @patch("polskiflow.diagnostic_views.load_dashboard_progress")
    def test_confirmed_recommendation_updates_only_profile_level(self, load, save):
        load.return_value = SimpleNamespace(
            display_name="Learner", daily_goal_lessons=6
        )

        response = self.client.post(
            "/diagnostic/",
            {"action": "apply-level", "recommended_level": "b1"},
        )

        self.assertRedirects(
            response,
            "/course/?level=B1&diagnostic=applied",
            fetch_redirect_response=False,
        )
        save.assert_called_once_with("access", "user-123", "Learner", "B1", 6)

    @patch("polskiflow.diagnostic_views.save_profile_settings")
    @patch("polskiflow.diagnostic_views.load_dashboard_progress")
    def test_unknown_recommendation_is_rejected_without_profile_write(self, load, save):
        response = self.client.post(
            "/diagnostic/",
            {"action": "apply-level", "recommended_level": "admin"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Некорректный рекомендованный уровень", status_code=400)
        load.assert_not_called()
        save.assert_not_called()

    def test_incomplete_post_is_rejected_and_preserves_answer(self):
        response = self.client.post(
            "/diagnostic/",
            {
                **correct_checked_answers(),
                "reception": "3",
                "production": "2",
                "interaction": "3",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Нужно оценить все четыре режима", status_code=400)
        self.assertContains(response, '<option value="3" selected>', status_code=400)

    def test_incomplete_checked_sample_is_rejected_and_preserves_answers(self):
        answers = diagnostic_post()
        answers.pop("check_8")

        response = self.client.post("/diagnostic/", answers)

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "все восемь коротких заданий", status_code=400)
        self.assertContains(
            response,
            'name="check_1" value="b" checked',
            status_code=400,
        )

    def test_checked_sample_can_lower_the_start_recommendation(self):
        answers = diagnostic_post(
            reception="5", production="5", interaction="5", mediation="5"
        )
        for task in CHECK_TASKS:
            answers[task["key"]] = next(
                value for value, _label in task["options"] if value != task["answer"]
            )

        response = self.client.post("/diagnostic/", answers)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Начни с A1")
        self.assertContains(response, "самооценка <strong>C2</strong>")
        self.assertContains(response, "короткая проверяемая проба <strong>A1</strong>")
        self.assertContains(response, "не подтверждает владение уровнем CEFR")

    def test_page_requires_authentication(self):
        self.auth_patch.stop()
        self.client.cookies.clear()

        response = self.client.get("/diagnostic/")

        self.assertRedirects(
            response,
            "/login/?next=%2Fdiagnostic%2F",
            fetch_redirect_response=False,
        )

    def test_course_confirms_applied_diagnostic_level(self):
        response = self.client.get("/course/?level=B1&diagnostic=applied")

        self.assertContains(response, "Уровень B1 сохранён в профиле")
