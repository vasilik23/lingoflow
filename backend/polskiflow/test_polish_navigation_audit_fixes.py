from datetime import datetime, timezone as utc
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from polskiflow.auth import ACCESS_COOKIE, SupabaseAuthError, SupabaseUser
from polskiflow.learning.models import Course, Lesson, Question, Topic
from polskiflow.learning.templatetags.ui import navigation_section
from polskiflow.progress_store import DashboardProgress


class PolishNavigationAuditTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("learner", "learner@example.test"),
        )
        self.auth = auth_patch.start()
        self.addCleanup(auth_patch.stop)

    def test_secondary_pages_keep_a_primary_tab_active(self):
        for route in ("mistake-notebook", "mistake-practice"):
            self.assertEqual(navigation_section(route), "practice")
        for route in (
            "learning-space", "saved-learning", "lesson-notes", "collections", "collection-action",
            "spanish-introductions-pilot", "spanish-directions-pilot",
            "spanish-shopping-pilot", "spanish-time-transport-pilot",
            "spanish-a2-pharmacy", "spanish-a2-weekend-plans",
        ):
            self.assertEqual(navigation_section(route), "learn")
        page = self.client.get("/mistakes/")
        self.assertContains(page, 'href="/practice/" class="nav-link active"')

    def test_materials_tab_has_a_visible_entry_in_learn(self):
        page = self.client.get("/learn/", follow=True)
        self.assertContains(page, 'class="learning-section-nav"')
        self.assertContains(page, 'href="/my-learning/"')
        self.assertContains(page, "Мои материалы")
        self.assertContains(page, 'class="nav-link ', count=3)

    def test_polish_navigation_keeps_level_selection_only_in_settings(self):
        learn = self.client.get("/learn/", follow=True)
        self.assertNotContains(learn, "learn-level-picker")
        self.assertContains(learn, 'href="/course/"')
        with patch("polskiflow.auth_views.load_dashboard_progress", return_value=DashboardProgress(
            "Learner", "B2", 0, frozenset(), True
        )):
            course = self.client.get("/learn/", follow=True)
            self.assertEqual(course.context["selected_level"], "B2")
            self.assertNotContains(course, "course-levels")
            self.assertNotContains(course, 'href="/settings/?next=%2Fcourse%2F#profile-course-level"')
            self.assertContains(course, 'name="q"')
            self.assertContains(course, 'name="completion"')
            profile = self.client.get("/settings/")
            self.assertContains(profile, 'id="profile-course-level" name="level"')
            self.assertContains(profile, '<option value="B2" selected>B2</option>', html=True)
            self.assertEqual(self.client.get("/course/?level=A2").context["selected_level"], "A2")

    def test_b2_course_checkpoints_list_topics_once_and_link_to_the_quiz(self):
        page = self.client.get("/course/?level=B2")
        checkpoints = page.context["course_checkpoints"]
        self.assertEqual(len(checkpoints), 3)
        self.assertEqual(len(checkpoints[0]["topics"]), 4)
        self.assertNotContains(page, 'class="exercise-support course-checkpoints">')
        self.assertNotContains(page, "Проверка блока")
        for link in checkpoints:
            quiz = self.client.get(link["url"])
            self.assertEqual(quiz.status_code, 200)
            self.assertTrue(quiz.context["questions"])

    def test_practice_defaults_to_profile_and_keeps_contextual_links(self):
        with patch("polskiflow.auth_views.load_profile_level", return_value="C1") as load:
            writing = self.client.get("/writing/")
            self.assertEqual(writing.context["selected_writing_level"], "C1")
            self.assertNotContains(writing, "writing-levels")
            self.assertNotContains(writing, 'href="/settings/?next=%2Fwriting%2F#profile-course-level"')
            self.assertNotContains(writing, 'href="/writing/exam/b1/"')
            exam = self.client.get("/exam/b1/?mode=skill")
            self.assertContains(exam, 'href="/writing/exam/b1/"')
            listening = self.client.get("/listening/")
            self.assertEqual(listening.context["listening_active_section"], "c1-listening")
            self.assertNotContains(listening, "listening-level-nav")
            self.assertContains(listening, 'id="listening-words"')
            load.assert_called_with("fixture", "learner")
            load.reset_mock()
            self.assertEqual(self.client.get("/writing/?level=A2").context["selected_writing_level"], "A2")
            self.assertEqual(self.client.get("/listening/?level=B1").context["listening_active_section"], "b1-listening")
            load.assert_not_called()
            load.return_value = "A2"
            self.assertEqual(self.client.get("/listening/").context["listening_active_section"], "a1-a2-listening")

    def test_practice_has_one_first_step_and_keeps_review_and_trainer_links(self):
        for recommendation in (None, {"title": "Аудирование", "href": "/listening/?level=B2"}):
            with self.subTest(recommendation=recommendation), patch(
                "polskiflow.auth_views.practice_recommendation", return_value=recommendation,
            ):
                response = self.client.get("/practice/")
                self.assertContains(response, 'class="nav-link ', count=3)
                self.assertContains(response, "data-word-decks-link", count=1)
                self.assertContains(response, 'aria-current="page" data-practice-tab="skills"')
                self.assertContains(response, 'href="/practice/?view=reviews#daily-review"')
                html = response.content.decode()
                if recommendation:
                    self.assertLess(html.index('id="polish-practice-focus-title"'), html.index('href="/listening/"'))
                    self.assertContains(response, 'data-polish-practice-focus href="/listening/?level=B2"')
                else:
                    self.assertNotContains(response, "data-polish-practice-focus")
                self.assertNotContains(response, 'id="daily-review"')
                self.assertNotContains(response, 'href="/dictionary/practice/?from=practice"')
                self.assertNotContains(response, 'href="/mistakes/"')
                review = self.client.get("/practice/?view=reviews")
                self.assertContains(review, 'aria-current="page" data-practice-tab="reviews"')
                self.assertContains(review, 'id="daily-review"')
                self.assertContains(review, 'href="/dictionary/practice/?from=practice"', count=1)
                self.assertContains(review, 'href="/mistakes/"', count=1)
                self.assertNotContains(review, 'href="/listening/"')
                more = html.split('<details class="exercise-support polish-practice-tools">', 1)[1].split("</details>", 1)[0]
                self.assertIn("data-practice-pairs-link", more)
                self.assertIn("data-practice-shadowing-link", more)
                self.assertNotIn('href="/listening/"', more)

    def test_daily_repeat_shows_the_combined_count_only_when_available(self):
        question = Question.objects.get(lesson_id="bio-reading-check", position=0)
        mistake = {"lesson_id": question.lesson_id, "question_position": question.position}
        word = {"id": "test-word", "word": "poznaję", "translation": "знакомлюсь"}
        future_word = {**word, "id": "future", "next_review_date": "2099-12-01"}
        with patch("polskiflow.auth_views.load_personal_words", return_value=[word, future_word]) as load_words, patch(
            "polskiflow.auth_views.load_mistakes", return_value=[mistake, mistake],
        ):
            self.assertContains(self.client.get("/"), 'href="/practice/#daily-review"')
            self.assertContains(self.client.get("/"), "Повторить · 2")
            self.assertContains(self.client.get("/practice/?view=reviews"), "Повторить · 2")
            self.assertNotContains(self.client.get("/practice/"), "Повторить ·")
            load_words.return_value = None
            self.assertNotContains(self.client.get("/"), "Повторить ·")
            self.assertNotContains(self.client.get("/practice/?view=reviews"), "Повторить ·")

    def test_review_count_and_actual_mistakes_ignore_archived_content(self):
        def add_question(key, *, course_active=True, topic_active=True, lesson_active=True, question_active=True):
            course = Course.objects.create(id=f"course-{key}", title="A1", level="A1", is_active=course_active)
            topic = Topic.objects.create(id=f"topic-{key}", course=course, title="Review", is_active=topic_active)
            lesson = Lesson.objects.create(id=f"lesson-{key}", topic=topic, title=key, plan_title=key,
                                           kind="quiz", is_active=lesson_active)
            Question.objects.create(lesson=lesson, position=0, prompt=key,
                                    options=["dobrze", "źle"], correct=0, is_active=question_active)
            return {"lesson_id": lesson.id, "question_position": 0}

        active = add_question("current")
        queue = [
            add_question("hidden-course", course_active=False),
            add_question("hidden-topic", topic_active=False),
            add_question("hidden-lesson", lesson_active=False),
            add_question("hidden-question", question_active=False),
            {**active, "question_position": 99},
            active, active,
        ]
        word = {"id": "due", "word": "słowo", "translation": "слово"}
        with patch("polskiflow.auth_views.load_personal_words", return_value=[word]), patch(
            "polskiflow.auth_views.load_mistakes", return_value=queue,
        ), patch("polskiflow.mistake_views.load_mistakes", return_value=queue):
            self.assertContains(self.client.get("/"), "Повторить · 2")
            practice = self.client.get("/practice/?view=reviews")
            self.assertContains(practice, "Повторить · 2")
            self.assertContains(practice, '<strong>Работа над ошибками</strong><span class="practice-tile-count">1</span>')
            self.assertContains(practice, '<strong>Повторение слов</strong><span class="practice-tile-count">1</span>')
            notebook = self.client.get("/mistakes/")
            self.assertEqual(notebook.context["mistake_count"], 1)
            session = self.client.get("/mistakes/practice/")
            self.assertEqual(session.context["remaining"], 1)
            self.assertEqual(session.context["question"].prompt, "current")

    def test_newly_due_word_at_warsaw_midnight_opens_from_today_and_practice(self):
        # 00:30 in Warsaw, still the previous date in UTC.
        now = datetime(2026, 12, 3, 23, 30, tzinfo=utc.utc)
        due = {"id": "due", "word": "słowo", "translation": "слово", "next_review_date": "2026-12-04"}
        later = {**due, "id": "later", "word": "jutro", "next_review_date": "2026-12-05"}
        with timezone.override("Europe/Warsaw"), patch("django.utils.timezone.now", return_value=now), patch(
            "polskiflow.auth_views.load_personal_words", return_value=[due, later],
        ), patch("polskiflow.reading_views.load_personal_words", return_value=[due, later]), patch(
            "polskiflow.auth_views.load_mistakes", return_value=[],
        ):
            self.assertContains(self.client.get("/"), "Повторить · 1")
            self.assertContains(self.client.get("/practice/?view=reviews"), '<strong>Повторение слов</strong><span class="practice-tile-count">1</span>')
            session = self.client.get("/dictionary/practice/")
            self.assertEqual(session.context["total"], 1)
            self.assertEqual(session.context["question"]["id"], "due")

    def test_exam_on_today_is_opt_in_not_a_side_effect_of_b1_level(self):
        dashboard = DashboardProgress("Learner", "B1", 0, frozenset(), True)
        with patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard):
            self.assertNotContains(self.client.get("/"), 'class="muted today-exam-link"')
            self.assertContains(self.client.get("/practice/"), 'href="/exam/b1/"')
            self.auth.return_value = SupabaseUser(
                "learner", "learner@example.test", polish_exam_goal=True,
            )
            self.assertContains(self.client.get("/"), 'class="muted today-exam-link"')
            self.assertNotContains(self.client.get("/practice/"), 'name="polish_exam_goal"')
            self.assertNotContains(self.client.get("/exam/b1/?mode=skill"), 'name="polish_exam_goal"')
            self.assertContains(self.client.get("/settings/"), 'name="polish_exam_goal" value="off"')

    @patch("polskiflow.auth_views.update_polish_exam_goal")
    def test_practice_uses_the_dedicated_exam_preference_submission(self, update):
        response = self.client.post("/practice/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "on",
        })
        self.assertRedirects(response, "/practice/", fetch_redirect_response=False)
        update.assert_called_once_with("fixture", True)

    @patch("polskiflow.auth_views.update_polish_exam_goal", side_effect=SupabaseAuthError("unavailable"))
    def test_exam_preference_error_is_visible_after_returning_to_practice(self, update):
        response = self.client.post("/practice/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "off",
        }, follow=True)
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, "Не удалось сохранить настройки.")

    @patch("polskiflow.auth_views.update_polish_exam_goal")
    def test_exam_toggle_returns_to_its_own_tab_but_rejects_external_returns(self, update):
        payload = {"form_action": "polish_exam_goal", "polish_exam_goal": "on"}
        response = self.client.post("/practice/", {**payload, "return_to": "b1-exam-prep"})
        self.assertRedirects(response, "/exam/b1/#exam-preference", fetch_redirect_response=False)
        update.assert_called_once_with("fixture", True)
        response = self.client.post("/practice/", {**payload, "return_to": "https://example.test"})
        self.assertRedirects(response, "/practice/", fetch_redirect_response=False)

    @patch("polskiflow.auth_views.update_polish_exam_goal", side_effect=SupabaseAuthError("unavailable"))
    def test_exam_toggle_error_returns_to_exam(self, update):
        response = self.client.post("/practice/", {
            "form_action": "polish_exam_goal", "polish_exam_goal": "on", "return_to": "b1-exam-prep",
        }, follow=True)
        self.assertRedirects(response, "/exam/b1/?exam_goal_error=1#exam-preference", fetch_redirect_response=False)
        self.assertContains(response, "Не удалось сохранить настройки.")
