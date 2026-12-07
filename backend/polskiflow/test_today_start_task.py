from datetime import date
from unittest.mock import patch
from django.test import TestCase
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress


class TodayStartTaskTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        auth = patch('polskiflow.auth.authenticate_access_token',return_value=SupabaseUser('learner','learner@example.test', polish_exam_goal=True))
        auth.start(); self.addCleanup(auth.stop)

    def page(self, tasks, available=True, level='A1', catalog=None, draft=None, due_words=0):
        dashboard = DashboardProgress('Learner',level,0,frozenset(),available)
        completed_count = sum(task['completed'] for task in tasks)
        progress = round(100 * completed_count / len(tasks)) if tasks else 0
        with patch('polskiflow.auth_views._daily_plan',return_value=(dashboard,tasks,completed_count,progress,15,due_words)), patch('polskiflow.auth_views.tasks',return_value=catalog or []), patch('polskiflow.auth_views.load_latest_lesson_draft',return_value=draft):
            return self.client.get('/')

    def task(self, id, completed=False, kind='words'):
        return dict(id=id,completed=completed,kind=kind,title=id,minutes=5,description='',emoji='')

    def test_start_skips_completed_lesson_and_links_directly_to_next(self):
        page = self.page([self.task('done',True),self.task('next'),self.task('later')])
        self.assertEqual(page.context['daily_start_task']['id'],'next')
        self.assertContains(page,'class="compact-button daily-action" href="/lesson/next/"')
        self.assertContains(page,'Продолжить занятия')
        self.assertContains(page, '<section class="daily-tasks-panel" id="daily-tasks" aria-labelledby="daily-tasks-title">')
        self.assertNotContains(page, '<details class="daily-tasks-panel"')
        self.assertNotContains(page,'class="compact-button daily-action" href="#daily-tasks"')

    def test_main_action_precedes_time_note_and_completed_plan_can_resume_a_draft(self):
        for completed in (False, True):
            with self.subTest(completed=completed):
                page = self.page([self.task("planned", completed)], catalog=[self.task("draft")],
                                 draft={"lesson_id": "draft", "step_index": 2})
                html = page.content.decode()
                self.assertLess(html.index('class="compact-button daily-action"'), html.index('daily-time-explanation'))
                self.assertContains(page, 'class="compact-button daily-action" href="/lesson/draft/"')
                if completed:
                    self.assertContains(page, 'aria-describedby="daily-resume-title"')

    def test_dictionary_recommendation_uses_its_actual_practice_route(self):
        page = self.page([self.task('dictionary-practice',kind='dictionary-review')])
        self.assertContains(page,'class="compact-button daily-action" href="/dictionary/practice/?from=today"')
        self.assertContains(page,'Начать занятия')
        due = self.page([self.task('dictionary-practice', kind='dictionary-review')], due_words=1)
        self.assertContains(due, 'Повторить · 1', count=1)
        self.assertNotContains(due, 'class="compact-button secondary" href="/dictionary/practice/?from=today"')

    def test_completed_plan_has_no_arbitrary_primary_repeat_and_empty_plan_offers_course(self):
        completed = self.page([self.task('done', True)])
        self.assertNotContains(completed, 'Повторить задание')
        self.assertContains(completed, '<h2 id="daily-start-title">Готово</h2>', html=True)
        self.assertNotContains(completed, 'class="compact-button daily-action" href="/lesson/done/"')
        self.assertNotContains(completed, "Повторить ·")
        review = self.page([self.task('done', True)], due_words=1)
        self.assertContains(review, 'class="compact-button secondary" href="/dictionary/practice/?from=today"')
        self.assertContains(review, "Повторить · 1")
        self.assertContains(completed, 'href="/lesson/done/"')  # Still reachable in the plan.
        empty = self.page([])
        self.assertIsNone(empty.context['daily_start_task'])
        self.assertContains(empty,'class="compact-button daily-action" href="/course/"')
        self.assertNotContains(empty,'Повторить задание')

    def test_completed_plan_uses_one_card_with_estimate_goal_and_tasks(self):
        page = self.page([self.task('lesson-1', True), self.task('lesson-2', True)])
        self.assertContains(page, 'class="card daily-card today-focus-card polish-daily-plan"', count=1)
        self.assertContains(page, '~10 из 10 мин', count=1)
        self.assertContains(page, 'Цель на день · 15 минут', count=1)
        self.assertContains(page, '<span>2 из 2</span>', count=1, html=True)
        self.assertContains(page, 'aria-valuenow="100"', count=1)
        self.assertContains(page, 'href="/lesson/lesson-1/"')
        self.assertContains(page, 'href="/lesson/lesson-2/"')
        self.assertNotContains(page, 'План на сегодня')
        self.assertNotContains(page, 'План на день')
        self.assertNotContains(page, 'На сегодня всё')

    def test_unavailable_progress_still_allows_start_without_claiming_completion(self):
        page = self.page([self.task('first')],available=False)
        self.assertContains(page,'Прогресс временно недоступен')
        self.assertContains(page,'class="compact-button daily-action" href="/lesson/first/"')

    def test_resume_replaces_daily_start_without_removing_plan(self):
        page = self.page([self.task('next')], catalog=[self.task('draft')],
                         draft={'lesson_id': 'draft', 'step_index': 2})
        self.assertContains(page, 'class="compact-button daily-action"', count=1)
        self.assertContains(page, 'class="compact-button daily-action" href="/lesson/draft/"')
        self.assertContains(page, 'Незавершённый урок')
        self.assertContains(page, 'href="/lesson/next/"')
        self.assertNotContains(page, 'class="card resume-card"')

    def test_b1_shows_exam_destination_without_second_daily_plan(self):
        page = self.page([self.task('next')], level='B1', available=False)
        self.assertContains(page, 'class="compact-button daily-action"', count=1)
        self.assertContains(page, 'href="/exam/b1/"')
        self.assertNotContains(page, 'exam-home-card')
        self.assertNotContains(page, 'минут по трём экзаменационным навыкам')
        self.assertContains(page, '<section class="daily-tasks-panel" id="daily-tasks" aria-labelledby="daily-tasks-title">')

    @patch('polskiflow.auth_views.load_mistakes')
    def test_today_only_suggests_available_mistake_questions(self, load):
        from polskiflow.learning.models import Question

        question = Question.objects.get(lesson_id="bio-reading-check", position=0)
        self.assertIsNotNone(question)
        catalog = [self.task(question.lesson_id)]
        valid = {'lesson_id': question.lesson_id, 'question_position': question.position}
        load.return_value = [valid, valid, {**valid, 'question_position': 999999}]
        result = self.page(catalog, catalog=catalog)
        self.assertContains(result, 'href="/mistakes/practice/?from=today"')
        self.assertEqual(result.context['mistake_count'], 1)
        for rows in ([], None):
            load.return_value = rows
            self.assertNotContains(self.page(catalog, catalog=catalog), '/mistakes/practice/?from=today')

    @patch("polskiflow.auth_views.load_mistakes")
    def test_today_recommends_the_largest_construction_with_a_stable_tie(self, load):
        catalog = [self.task(key) for key in ("housing-grammar", "housing-quiz", "past-grammar")]
        load.return_value = [
            {"lesson_id": "housing-grammar", "question_position": 0},
            {"lesson_id": "housing-quiz", "question_position": 1},
            {"lesson_id": "past-grammar", "question_position": 0},
            {"lesson_id": "past-grammar", "question_position": 0},
        ]
        result = self.page(catalog, catalog=catalog)
        self.assertEqual(result.context["recommended_focus"]["count"], 2)
        self.assertContains(result, 'href="/mistakes/practice/?focus=nie-ma-genitive&amp;from=today"')
        self.assertContains(result, "Родительный падеж после nie ma · 2")
        self.assertContains(result, 'class="compact-button daily-action"', count=1)
        load.return_value.pop(0)
        self.assertEqual(self.page(catalog, catalog=catalog).context["recommended_focus"]["id"], "nie-ma-genitive")

    @patch("polskiflow.auth_views.load_b1_mock_attempts")
    def test_weekly_attempt_status_uses_current_iso_week_for_b1(self, load):
        for attempted_at, shown in (
            ("2026-12-01T10:00:00Z", True),
            ("2026-11-29T10:00:00Z", False),
            ("2026-12-06T10:00:00Z", False),
            ("2026-11-31T10:00:00Z", False),
            (None, False),
        ):
            with self.subTest(attempted_at=attempted_at):
                score = {
                    "attempted_at": attempted_at, "listening_correct": 0,
                    "reading_correct": 1, "grammar_correct": 2,
                }
                load.side_effect = lambda *_args, window=None, **_kwargs: [score] if attempted_at and window is None else None
                with patch("polskiflow.auth_views.timezone.localdate", side_effect=lambda timestamp=None: timestamp.date() if timestamp else date(2026, 12, 1)):
                    page = self.page([self.task("next")], level="B1")
                self.assertEqual(page.context["weekly_mock_attempted"], shown)
                self.assertNotContains(page, 'class="weekly-mock-delta"')
                self.assertEqual(page.context["weekly_mock_score"], {"correct": 3, "total": 7} if shown else None)
                self.assertContains(page, "Есть попытка за эту неделю · 3 из 7", count=int(shown))
                self.assertContains(page, "Есть попытка за эту неделю", count=int(shown))
                self.assertContains(page, 'href="/exam/b1/#exam-results-title"', count=int(shown))
        load.assert_any_call("fixture", "learner", limit=1)
        load.reset_mock()
        self.page([self.task("next")], level="A2")
        load.assert_not_called()

    @patch("polskiflow.auth_views.load_b1_mock_attempts")
    def test_today_shows_previous_week_score_from_a_separate_bounded_read(self, load):
        def attempts(_token, _owner, *, limit, window=None):
            self.assertEqual(limit, 1)
            if window:
                self.assertEqual(tuple(day.date() for day in window), (date(2026, 11, 23), date(2026, 11, 30)))
                return [{"listening_correct": 1, "reading_correct": 1, "grammar_correct": 3}]
            return [{"attempted_at": "2026-12-01T10:00:00Z",
                     "listening_correct": 1, "reading_correct": 2, "grammar_correct": grammar_correct}]

        load.side_effect = attempts
        with patch("polskiflow.auth_views.timezone.localdate", side_effect=lambda timestamp=None: timestamp.date() if timestamp else date(2026, 12, 1)):
            for grammar_correct, label in ((0, "-2"), (2, "0"), (3, "+1")):
                with self.subTest(label=label):
                    page = self.page([self.task("next")], level="B1")
                    self.assertContains(page, f"Есть попытка за эту неделю · {3 + grammar_correct} из 7")
                    self.assertContains(page, "Прошлая неделя · 5 из 7")
                    self.assertContains(page, f"Разница в баллах {label}")
