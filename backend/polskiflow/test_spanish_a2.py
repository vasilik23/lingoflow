from datetime import date
from urllib.parse import urlencode
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.study_review_store import StudyRow

OWNER = "eb3a9699-6dee-4820-9071-1417c2d5a659"
DAY = date(2026, 12, 3)
TOMORROW = date(2026, 12, 4)
A2 = (
    "a2-reschedule", "a2-order-mixup", "a2-yesterday", "a2-pharmacy",
    "a2-weekend-plans", "a2-hotel-luggage", "a2-exchange-size", "a2-train-cancelled",
    "a2-doctor-appointment", "a2-apartment-repair", "a2-restaurant-allergy",
)


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishA2Tests(TestCase):
    def setUp(self):
        session = patch("polskiflow.auth.authenticate_access_token", side_effect=lambda token: SupabaseUser(
            OWNER, "learner@example.test", token,
        ))
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def test_spanish_writing_prioritizes_draft_without_posting_its_text(self):
        path = reverse(BY_ID["cafe"].route)
        page = self.client.get(path, {"phase": "write"})
        self.assertContains(page, "spanish-writing-step.css")
        self.assertContains(page, 'id="cafe-title"', count=1)
        self.assertContains(page, "data-spanish-draft-status")
        html = page.content.decode()
        self.assertLess(html.index('id="cafe-draft"'), html.index("spanish-writing-optional"))
        draft_tag = html.split('<textarea id="cafe-draft"', 1)[1].split(">", 1)[0]
        self.assertNotIn("name=", draft_tag)
        self.assertContains(page, 'data-phrase-builder')

    def test_a1_writing_uses_optional_self_check_and_not_an_automatic_grade(self):
        for locale, summary in (
            ("ru", "Образец и самопроверка"),
            ("pl", "Przykład i samodzielne sprawdzenie"),
            ("en", "Example and self-check"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                lesson = BY_ID["cafe"]
                page = self.client.get(reverse(lesson.route), {"phase": "write"})
                self.assertContains(page, f"<summary>{summary}</summary>")
                self.assertContains(page, '<details class="study-answer" data-spanish-writing-self-check>')
                self.assertContains(page, f'<p lang="es">{lesson.answer}</p>')
                check = page.context["writing_self_check"]
                self.assertEqual(len(check["checks"]), 3)
                for item in check["checks"]:
                    self.assertContains(page, f"<li>{item}</li>", html=True)
                self.assertContains(page, f'<p class="muted" id="cafe-draft-self-check">{check["note"]}</p>', html=True)
                self.assertIn("cafe-draft-self-check", page.content.decode().split('<textarea id="cafe-draft"')[1].split(">")[0])

    def test_signed_in_spanish_lesson_starts_with_one_compact_header(self):
        for lesson_id in ("cafe", "a2-order-mixup", "b1-job-interview", "b2-budget-negotiation"):
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                path = reverse(lesson.route)
                start = self.client.get(path)
                self.assertContains(start, "spanish-lesson-start.css")
                self.assertContains(start, 'id="cafe-title"', count=1)
                self.assertContains(start, 'id="lesson-step-label"', count=1)
                self.assertContains(start, 'name="answer"')
                self.assertContains(start, 'data-spanish-rate="0.72"')
                self.assertContains(start, f'href="/learn/?level={lesson.level}#study-level-{lesson.level}"')
                self.assertNotContains(start, "Сначала послушай. Если нужно, открой текст диалога.")

        self.assertNotContains(Client().get(reverse("spanish-guest-demo")), "spanish-lesson-start.css")

    def test_learn_offers_both_levels_without_prerequisites(self):
        learn = self.client.get(reverse("learn-hub"))
        self.assertContains(learn, 'data-spanish-learn-shelf="A1">')
        self.assertNotContains(learn, 'data-spanish-learn-shelf="A2"')
        self.assertNotContains(learn, 'id="study-level-A2"')
        catalogue_a2 = self.client.get(reverse("learn-hub"), {"level": "A2"})
        self.assertContains(catalogue_a2, 'id="study-level-A2"')
        self.assertContains(learn, 'data-spanish-learn-next', count=1)
        self.assertContains(learn, 'Начать урок')
        self.assertEqual(len(learn.context["study_state"]["lesson_groups"]["A1"]), 12)
        self.assertEqual([x["id"] for x in learn.context["study_state"]["lesson_groups"]["A2"]], list(A2))
        self.assertEqual(learn.context["study_state"]["next_lesson"]["id"], "cafe")
        for study_id in A2:
            path = reverse(BY_ID[study_id].route)
            self.assertContains(catalogue_a2, f'href="{path}"')
            screen = self.client.get(path)
            self.assertContains(screen, "Испанский A2")
            self.assertContains(screen, 'href="/learn/?level=A2#study-level-A2"')
            self.assertContains(screen, 'aria-current="true"')
            self.assertRedirects(Client().get(path), reverse("login") + "?" + urlencode({"next": path}),
                                 fetch_redirect_response=False)
        self.client.cookies[ACCESS_COOKIE] = "pl"
        self.assertNotContains(self.client.get(reverse("learn-hub"), follow=True), 'id="study-level-A2"')

    def test_explicit_level_shows_only_its_shelf_and_recommendation(self):
        for level, other in (("A1", "A2"), ("A2", "A1")):
            learn = self.client.get(reverse("learn-hub"), {"level": level})
            self.assertContains(learn, f'data-spanish-learn-shelf="{level}" open>')
            self.assertNotContains(learn, f'data-spanish-learn-shelf="{other}"')
            self.assertEqual(learn.context["learn_next"]["level"], level)
            self.assertEqual(learn.context["study_state"]["next_lesson"]["id"], "cafe")
            self.assertEqual(learn.context["learn_level"], level)
        self.assertEqual(self.client.get(reverse("learn-hub"), {"level": "C2"}).context["learn_level"], "")

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid",
                       SUPABASE_ANON_KEY="test-key")
    def test_completed_course_still_lists_lessons_and_offers_practice(self):
        rows = {lesson_id: StudyRow(lesson_id, completed_on=DAY) for lesson_id in BY_ID}
        with patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            learn = self.client.get(reverse("learn-hub"))
            self.assertContains(learn, 'id="spanish-learn-done-title"')
            self.assertContains(learn, 'href="/practice/">Практика')
            self.assertNotContains(learn, 'data-spanish-learn-shelf="A2"')
            self.assertNotContains(learn, 'data-spanish-learn-next')
            self.assertNotContains(learn, 'data-study-resume-level')

    def test_a2_writing_and_review_work_for_all_lessons(self):
        for study_id in A2:
            with self.subTest(study_id=study_id):
                lesson = BY_ID[study_id]
                path = reverse(lesson.route)
                wrong_start = "1" if lesson.correct_answers[0] == "0" else "0"
                correct_retry = lesson.correct_answers[1]
                self.assertRedirects(self.client.post(path, {"action": "start", "answer": wrong_start}), path + "?phase=retry")
                self.assertContains(self.client.get(path + "?phase=retry"), lesson.dialogue_es[1])
                self.assertRedirects(self.client.post(path + "?phase=retry", {"action": "retry", "answer": correct_retry}),
                                     path + "?phase=write")
                write = self.client.get(path + "?phase=write")
                self.assertContains(write, "2–3")
                self.assertContains(write, lesson.copy["ru"][7])
                self.assertContains(write, lesson.answer)
                self.assertContains(write, 'class="study-write-checklist"')
                for item in lesson.checklist["ru"]:
                    self.assertContains(write, item)
                self.assertEqual(self.client.get(reverse("home")).context["study_state"]["next_lesson"]["id"], study_id)

                with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY):
                    self.assertRedirects(self.client.post(path + "?phase=write", {"action": "finish"}),
                                         path + "?phase=done")
                    self.assertContains(self.client.get(path + "?phase=done"), 'value="save"')
                    self.assertRedirects(self.client.post(path + "?phase=done", {"action": "save"}),
                                         path + "?phase=done")
                    practice = self.client.get(reverse("practice-hub"), {"view": "reviews"})
                    upcoming = practice.context["study_state"]["upcoming_lessons"]
                    self.assertTrue(any(x["id"] == study_id and x["due"] == TOMORROW for x in upcoming))
                    self.assertContains(practice, f'href="{path}?phase=review"')
                    if study_id != A2[-1]:
                        next_id = A2[A2.index(study_id) + 1]
                        next_path = reverse(BY_ID[next_id].route)
                        self.assertContains(practice, f'href="{next_path}"')
                        self.assertContains(self.client.get(path + "?phase=done"), f'href="{next_path}"')
                        self.assertEqual(self.client.get(reverse("home")).context["study_state"]["next_lesson"]["id"],
                                         next_id)
                with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=TOMORROW):
                    review = self.client.get(path + "?phase=review", follow=True)
                    self.assertContains(review, lesson.copy["ru"][-1])
                    self.assertContains(review, lesson.phrase)
                    self.assertRedirects(self.client.post(path + "?phase=done", {"action": "reviewed"}),
                                         path + "?phase=done")
        a1 = self.client.get(reverse("learn-hub")).context["study_state"]["lesson_groups"]["A1"]
        self.assertFalse(any(x["completed"] or x["due"] for x in a1))

    def test_a2_instruction_chrome_and_checklists_follow_the_interface(self):
        lesson = BY_ID[A2[0]]
        for locale, name in (("ru", "Испанский A2"), ("pl", "Hiszpański A2"), ("en", "Spanish A2")):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                write = self.client.get(reverse(lesson.route) + "?phase=write")
                self.assertEqual(write.headers["Content-Language"], locale)
                self.assertContains(write, name)
                self.assertContains(write, lesson.checklist[locale][0])

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid",
                       SUPABASE_ANON_KEY="test-key")
    def test_learn_displays_separate_localized_counts_without_guessing_during_an_outage(self):
        rows = {A2[-1]: StudyRow(A2[-1], completed_on=DAY)}
        with patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            for locale, a1, a2 in (
                ("ru", "Пройдено 0 из 12 уроков", "Пройдено 1 из 11 уроков"),
                ("pl", "Ukończono 0 z 12 lekcji", "Ukończono 1 z 11 lekcji"),
                ("en", "0 of 12 lessons completed", "1 of 11 lessons completed"),
            ):
                with self.subTest(locale=locale):
                    self.client.cookies["django_language"] = locale
                    learn = self.client.get(reverse("learn-hub"))
                    self.assertContains(learn, a2)
                    self.assertContains(learn, '<progress aria-labelledby="study-progress-A2" max="11" value="1"></progress>', html=True)
                    level_a1 = self.client.get(reverse("learn-hub"), {"level": "A1"})
                    self.assertContains(level_a1, a1)
                    self.assertContains(level_a1, '<progress aria-labelledby="study-progress-A1" max="12" value="0"></progress>', html=True)
        with patch("polskiflow.study_review_store.load_study_rows", return_value=None):
            learn = self.client.get(reverse("learn-hub"))
            self.assertNotContains(learn, "study-progress-summary")
            self.assertNotContains(learn, "<progress")
            self.assertNotContains(learn, 'data-spanish-learn-shelf="A2"')
            self.assertNotContains(learn, 'data-spanish-learn-next')
            self.assertNotContains(learn, 'Все доступные уроки пройдены')

    def test_level_continue_prefers_the_in_progress_step_without_unlocking_a1(self):
        learn_url = reverse("learn-hub")
        self.assertNotContains(self.client.get(learn_url), "data-study-resume-level")
        mission = BY_ID[A2[-1]]
        target = reverse(mission.route)
        self.assertRedirects(
            self.client.post(target, {"action": "start", "answer": mission.correct_answers[0]}),
            target + "?phase=write",
        )
        for locale, label in (("ru", "Продолжить A2"), ("pl", "Kontynuuj A2"), ("en", "Continue A2")):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                learn = self.client.get(learn_url)
                self.assertContains(learn, label.rsplit(" A2", 1)[0])
                self.assertContains(learn, 'data-spanish-learn-shelf="A2">')
                self.assertContains(learn, 'data-spanish-learn-next', count=1)
                self.assertContains(learn, f'href="{target}?phase=write" aria-describedby="spanish-learn-next-title" data-spanish-learn-next')
                self.assertEqual(learn.context["study_state"]["next_lesson"]["id"], mission.id)
        self.assertRedirects(self.client.post(target + "?phase=write", {"action": "finish"}), target + "?phase=done")
        first_a2 = reverse(BY_ID[A2[0]].route)
        learn = self.client.get(learn_url)
        self.assertContains(learn, f'href="{first_a2}" aria-describedby="spanish-learn-next-title" data-spanish-learn-next')

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid",
                       SUPABASE_ANON_KEY="test-key")
    def test_fully_completed_level_has_no_continue_link(self):
        rows = {lesson_id: StudyRow(lesson_id, completed_on=DAY) for lesson_id in A2}
        with patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            learn = self.client.get(reverse("learn-hub"), {"level": "A2"})
            self.assertContains(learn, "Пройдено 11 из 11 уроков")
            self.assertNotContains(learn, "data-spanish-learn-next")

    def test_registration_from_shared_a2_lesson_suggests_spanish(self):
        destination = reverse(BY_ID[A2[0]].route)
        query = urlencode({"next": destination})
        response = Client().get(reverse("register") + "?" + query)
        self.assertContains(response, '<option value="es" selected>Испанский · A1–B2</option>', html=True)

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid",
                       SUPABASE_ANON_KEY="test-key")
    def test_a2_account_rows_use_new_id_without_touching_a1(self):
        lesson = BY_ID[A2[0]]
        path = reverse(lesson.route)
        rows = {"cafe": StudyRow("cafe", completed_on=DAY, due_on=TOMORROW)}

        def finish(_token, _owner, _language, lesson_id, today):
            rows[lesson_id] = StudyRow(lesson_id, completed_on=today)
            return rows[lesson_id]

        def save(_token, _owner, _language, lesson_id, _today):
            rows[lesson_id] = StudyRow(lesson_id, completed_on=DAY, due_on=TOMORROW)
            return rows[lesson_id]

        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=DAY),
            patch("polskiflow.study_review_store.load_study_rows", side_effect=lambda *_: dict(rows)),
            patch("polskiflow.study_review_store.finish_study_lesson", side_effect=finish) as write,
            patch("polskiflow.study_review_store.save_study_phrase", side_effect=save) as schedule,
        ):
            self.assertRedirects(self.client.post(path + "?phase=write", {"action": "finish"}), path + "?phase=done")
            self.assertRedirects(self.client.post(path + "?phase=done", {"action": "save"}), path + "?phase=done")
            other_browser = Client()
            other_browser.cookies[ACCESS_COOKIE] = "es"
            reviews = other_browser.get(reverse("practice-hub")).context["study_state"]["upcoming_lessons"]
            self.assertEqual([x["id"] for x in reviews], ["cafe", lesson.id])
        write.assert_called_once_with("es", OWNER, "es", lesson.id, DAY)
        schedule.assert_called_once_with("es", OWNER, "es", lesson.id, DAY)
        self.assertEqual(rows["cafe"], StudyRow("cafe", completed_on=DAY, due_on=TOMORROW))
