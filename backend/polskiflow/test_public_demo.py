import hashlib
import json
import re
from pathlib import Path
from unittest.mock import patch

from django.core import signing
from django.test import Client, TestCase, override_settings
from django.utils.translation import override
from polskiflow.learning.templatetags.ui import ui_text

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.domain.public_demo import DEMO_SALT, demo_version
from polskiflow.public_demo_store import load_demo_lesson
from polskiflow.public_mission import RESUME_SALT
from polskiflow.learning.models import Lesson, Question


class PublicDemoTests(TestCase):
    def exercise(self, level='A1'):
        return self.client.get('/demo/', {'level': level, 'step': 'exercise'})

    def answer(self, value, level='A1', **extra):
        response = self.exercise(level)
        return self.client.post('/demo/?level=' + level, {'state': response.context['state'], 'answer': value, **extra}, follow=True)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_guest_trials_explain_the_first_week_without_saving_demo_progress(self):
        from polskiflow.spanish_lessons import CAFE

        self.assertNotContains(self.exercise(), "data-trial-first-week")
        self.assertNotContains(self.client.get("/demo/es/"), "data-trial-first-week")
        self.assertNotContains(self.client.get("/demo/?level=B1&mission=meeting"), "data-trial-first-week")
        a1 = self.answer("0")
        a2 = self.answer("0", level="A2")
        b1 = self.client.post("/demo/?level=B1&mission=meeting", {"step": "2", "answer": "0"})
        es = self.client.post("/demo/es/", {"answer": CAFE.correct_answers[0]})
        for page, suggestion in (
            (a1, "представься"),
            (a2, "прочитай короткий текст"),
            (b1, "объяснять причину"),
            (es, "заказ в кафе, знакомство"),
        ):
            self.assertContains(page, "data-trial-first-week", count=1)
            self.assertContains(page, suggestion)
            self.assertContains(page, "Ответ из демо не попадёт в прогресс.", count=1)
            self.assertContains(page, 'href="/register/' if page is es else 'href="/register/?next=')
        wrong_answer = next(x for x in ("0", "1", "2") if x != CAFE.correct_answers[0])
        self.assertNotContains(self.client.post("/demo/es/", {"answer": wrong_answer}), "data-trial-first-week")
        for language, suggestion in (
            ("pl", "Od czego zacząć w pierwszym tygodniu"),
            ("en", "Where to start in your first week"),
        ):
            self.client.cookies["django_language"] = language
            self.assertContains(self.client.post("/demo/es/", {"answer": CAFE.correct_answers[0]}), suggestion)
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        with patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser(
            "fixture", "learner@example.test", "es",
        )):
            es = self.client.post("/demo/es/", {"answer": CAFE.correct_answers[0]})
            self.assertNotContains(es, "data-trial-first-week")
            self.assertContains(es, '?phase=write')

    @patch('polskiflow.auth_views._daily_plan')
    @patch('polskiflow.auth_views.load_latest_lesson_draft')
    def test_guest_root_renders_login_without_loading_account_data(self, draft, plan):
        response = self.client.get('/')
        self.assertTemplateUsed(response, 'auth/form.html')
        self.assertContains(response, 'action="/login/"')
        self.assertNotContains(response, 'Как проходит обучение')
        self.assertContains(response, 'auth-entry-footer')
        self.assertContains(response, 'href="/demo/"')
        self.assertContains(response, 'href="/register/"')
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        draft.assert_not_called()
        plan.assert_not_called()
        self.assertEqual(self.client.head('/').status_code, 200)
        self.assertEqual(self.client.post('/').status_code, 405)

    def test_start_footer_keeps_privacy_without_a_duplicate_demo_link(self):
        for language in ("ru", "pl", "en"):
            with self.subTest(language=language):
                self.client.cookies["django_language"] = language
                login_page = self.client.get("/")
                self.assertContains(login_page, '<footer class="auth-entry-footer">', count=1)
                self.assertContains(login_page, 'href="/demo/"')
                register_page = self.client.get("/register/")
                self.assertContains(register_page, '<footer class="auth-entry-footer">', count=1)
                self.assertContains(register_page, 'href="/demo/"')
                self.assertNotContains(register_page, '<a class="compact-button secondary" href="/privacy/"')

    def test_start_redirects_to_login(self):
        page = self.client.get("/start/")
        self.assertRedirects(page, "/login/", fetch_redirect_response=False)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_guest_entry_keeps_login_steps_privacy_and_demo_links(self):
        for language, steps_heading in (
            ('ru', 'Как проходит обучение'),
            ('pl', 'Jak wygląda nauka'),
            ('en', 'How learning works'),
        ):
            with self.subTest(language=language):
                self.client.cookies['django_language'] = language
                page = self.client.get('/')
                self.assertContains(page, 'action="/login/"')
                self.assertNotContains(page, steps_heading)
                self.assertContains(page, 'href="/register/"')
                register_page = self.client.get('/register/')
                self.assertNotContains(register_page, steps_heading)
                self.assertContains(register_page, 'href="/privacy/"')
                self.assertContains(register_page, 'href="/demo/"')
                self.assertNotContains(register_page, '<a class="compact-button secondary" href="/privacy/"')

    @override_settings(
        SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
        ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
        STUDY_ACCOUNT_SYNC_ENABLED=True,
        STUDY_LANGUAGE_SWITCH_ENABLED=True,
    )
    def test_guest_trial_frame_keeps_privacy_link_and_language_switcher_without_theme_control(self):
        for path, course in (
            ('/demo/?level=A1', 'pl'),
            ('/demo/?level=A2&step=exercise', 'pl'),
            ('/demo/?level=B1&mission=meeting', 'pl'),
            ('/demo/en/', 'en'),
            ('/demo/es/', 'es'),
            ('/demo/it/', 'it'),
        ):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertTemplateUsed(page, 'partials/public_trial_header.html')
                self.assertContains(page, f'class="trial-course-icon trial-course-{course}"')
                self.assertContains(page, 'id="trial-lesson-title"', count=1)
                self.assertNotContains(page, 'data-theme-select aria-label=')
                self.assertNotContains(page, 'class="compact-button secondary" href="/privacy/"')
                expected_register = "/register/" if course == "pl" else f"/register/?course={'it-pilot' if course == 'it' else course}"
                self.assertContains(page, f'class="compact-button secondary entry-login-link" href="{expected_register}"')
                self.assertNotContains(page, 'href="/" class="compact-button')
                if 'mission=meeting' not in path:
                    self.assertContains(page, 'class="public-levels"')
                    self.assertContains(page, 'href="/demo/"')
                    self.assertContains(page, 'href="/demo/en/"')
                    self.assertContains(page, 'href="/demo/es/"')
                    self.assertContains(page, 'href="/demo/it/"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, ENGLISH_COURSE_ENABLED=True)
    def test_english_guest_demo_checks_answer_without_progress(self):
        guest = Client(enforce_csrf_checks=True)
        guest.cookies["django_language"] = "ru"
        demo = "/demo/en/"
        self.assertContains(guest.get(demo), "Could I get a flat white to go, please?")
        token = {"csrfmiddlewaretoken": guest.cookies["csrftoken"].value}
        self.assertContains(guest.post(demo, {**token, "answer": "bill"}), "Не совсем")
        done = guest.post(demo, {**token, "answer": "coffee"})
        self.assertContains(done, "Верно!")
        self.assertContains(done, "С чего начать на первой неделе")
        self.assertContains(done, 'href="/register/?course=en"')

    def test_intro_omits_duplicate_sample_and_keeps_a2_demo_route(self):
        lesson = load_demo_lesson('A2')
        page = self.client.get('/')
        self.assertNotContains(page, 'public-product-example')
        self.assertNotContains(page, 'data-intro-quiz')
        self.assertContains(self.exercise('A2'), lesson['question']['prompt'])

    def test_all_levels_start_with_theory_then_exercise_without_answer_leak(self):
        for level in ('A1', 'A2', 'B1'):
            lesson = load_demo_lesson(level)
            page = self.client.get('/demo/', {'level': level})
            self.assertEqual(page.context['step'], 'theory')
            self.assertContains(page, lesson['theory'][1])
            self.assertContains(page, 'aria-current="step"', count=1)
            exercise = self.exercise(level)
            self.assertEqual(exercise.context['step'], 'exercise')
            self.assertContains(exercise, 'name="answer"', count=len(lesson['question']['options']))
            self.assertNotContains(exercise, lesson['question']['explanation'])
            self.assertNotContains(exercise, 'Правильный ответ:')
            self.assertEqual(exercise['Cache-Control'], 'private, no-store')

    @patch('polskiflow.auth_views.save_profile_settings')
    @patch('polskiflow.lesson_views.save_lesson_completion_result')
    def test_correct_and_wrong_answers_show_feedback_and_result_without_writes(self, completion, profile):
        for level in ('A1', 'A2', 'B1'):
            question = load_demo_lesson(level)['question']
            for value, passed in ((question['correct'], True), ((question['correct'] + 1) % len(question['options']), False)):
                result = self.answer(str(value), level, score='100')
                self.assertEqual(len(result.redirect_chain), 1)
                self.assertEqual(result.context['step'], 'result')
                self.assertEqual(result.context['correct'], passed)
                self.assertContains(result, question['explanation'], count=1)
                self.assertContains(result, ('1' if passed else '0') + ' / 1')
                self.assertContains(result, 'href="/register/?next=')
                self.assertContains(result, 'а не проверка уровня')
                self.assertNotIn('sessionid', result.cookies)
        profile.assert_not_called()
        completion.assert_not_called()

    def test_result_shows_feedback_before_the_next_action(self):
        lesson = load_demo_lesson('B1')
        result = self.answer(str(lesson['question']['correct']), level='B1')
        html = result.content.decode()
        self.assertContains(result, 'public-demo-outcome')
        self.assertLess(html.index('id="demo-feedback-title"'), html.index('class="complete-next"'))
        self.assertNotContains(result, 'К результату')
        self.assertContains(result, 'Мини-урок завершён', count=1)

    def test_english_b1_demo_heading_matches_the_question(self):
        self.client.cookies['django_language'] = 'en'
        theory = self.client.get('/demo/', {'level': 'B1'})
        exercise = self.exercise('B1')
        for page in (theory, exercise):
            self.assertContains(page, 'Giving a reason with ponieważ')
            self.assertNotContains(page, 'Indirect Speech')
        self.assertContains(exercise, 'Uczę się regularnie, ___ chcę dobrze zdać egzamin.')
        options = exercise.context['lesson']['question']['options']
        result = self.answer(str(options.index('ponieważ')), 'B1')
        self.assertTrue(result.context['correct'])
        self.assertContains(result, 'ponieważ')

    def test_invalid_duplicate_and_missing_values_are_rejected(self):
        for value in ('-1', '100', 'true', '01', ['0', '1']):
            self.assertEqual(self.answer(value).status_code, 400)
        self.assertEqual(self.client.post('/demo/', {}).status_code, 400)
        state = self.exercise().context['state']
        self.assertEqual(self.client.post('/demo/', {'state': [state, state], 'answer': '1'}).status_code, 400)

    def test_signed_state_expiry_content_changes_and_cross_level_are_rejected(self):
        response = self.exercise()
        state = response.context['state']
        self.assertEqual(self.client.post('/demo/', {'state': state + 'bad', 'answer': '1'}).status_code, 400)
        with patch('django.core.signing.TimestampSigner.unsign', side_effect=signing.SignatureExpired()):
            self.assertEqual(self.client.post('/demo/', {'state': state, 'answer': '1'}).status_code, 400)
        self.assertEqual(self.client.post('/demo/?level=B1', {'state': state, 'answer': '1'}).status_code, 400)
        Question.objects.filter(lesson_id='grammar', position=0).update(prompt='Changed')
        self.assertEqual(self.client.post('/demo/', {'state': state, 'answer': '1'}).status_code, 400)

    def test_result_requires_valid_current_review_and_survives_refresh_and_language_change(self):
        lesson = load_demo_lesson('B1')
        response = self.answer(str(lesson['question']['correct']), 'B1')
        url = response.redirect_chain[-1][0] + '&step=result'
        self.assertEqual(self.client.get(url).context['step'], 'result')
        self.client.post('/language/', {'language': 'en', 'next': url})
        page = self.client.get(url)
        self.assertContains(page, 'Mini-lesson completed')
        self.assertEqual(page.context['correct'], True)
        for review in ('invalid', signing.dumps({'version': demo_version(lesson), 'answer': True}, salt=DEMO_SALT), signing.dumps({'version': demo_version(lesson), 'answer': 99}, salt=DEMO_SALT)):
            self.assertEqual(self.client.get('/demo/', {'level': 'B1', 'step': 'result', 'review': review}).status_code, 400)
        self.assertEqual(self.client.get('/demo/?level=B1&step=result').context['step'], 'theory')
        self.assertEqual(self.client.get('/demo/', {'level': 'B1', 'review': ['bad', 'bad']}).status_code, 400)

    def test_inactive_or_missing_materials_degrade_without_hiding_intro(self):
        Lesson.objects.filter(id='past-grammar').update(is_active=False)
        self.assertContains(self.client.get('/demo/?level=A2'), 'временно недоступно', status_code=503)
        page = self.client.get('/')
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'public-example-selected')
        self.assertContains(self.client.get('/register/'), 'href="/demo/"')
        Question.objects.filter(lesson_id='grammar').update(is_active=False)
        self.assertEqual(self.client.get('/demo/').status_code, 503)

    def test_csrf_methods_and_fallback_level(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post('/demo/', {}).status_code, 403)
        self.assertEqual(self.client.delete('/demo/').status_code, 405)
        self.assertEqual(self.client.post('/start/').status_code, 405)
        self.assertEqual(self.client.head('/demo/').status_code, 200)
        self.assertEqual(self.client.get('/demo/?level=C2').context['level'], 'A1')

    def test_translated_materials_and_demo_discovery_links(self):
        for language, title in (('pl', 'Zadanie próbne'), ('en', 'Sample exercise')):
            self.client.cookies['django_language'] = language
            for level in ('A1', 'A2', 'B1'):
                lesson = load_demo_lesson(level)
                with override(language):
                    for text in [lesson['theory_title'], *lesson['theory'], lesson['question']['prompt'], lesson['question']['explanation']]:
                        self.assertFalse(re.search('[А-Яа-яЁё]', ui_text(text)), (language, level, text))
                self.assertContains(self.exercise(level), title)
                self.assertEqual(self.answer('1', level).status_code, 200)
        self.assertContains(self.client.get('/register/'), 'href="/demo/"')

    def test_intro_shows_localized_spanish_demo_link_only_when_open(self):
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True):
            for language, label in (
                ('ru', 'Испанский'),
                ('pl', 'Hiszpański'),
                ('en', 'Spanish'),
            ):
                with self.subTest(language=language):
                    self.client.cookies['django_language'] = language
                    page = self.client.get('/demo/')
                    self.assertContains(page, 'href="/demo/es/"')
                    self.assertContains(page, label)
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
            self.assertNotContains(self.client.get('/demo/'), 'href="/demo/es/"')

    def test_contextual_login_and_registration_use_spanish_guest_demo_without_javascript(self):
        target = "/pilot/es/a1/cafe/?phase=write"
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, STUDY_LANGUAGE_SWITCH_ENABLED=True):
            for path in ("/login/", "/register/"):
                context = self.client.get(path, {"next": target})
                self.assertEqual(context.context["guest_demo_url"], "/demo/es/")
                self.assertEqual(context.context["next"], target)
                if path == "/register/":
                    self.assertContains(context, 'href="/demo/es/"')
                plain = self.client.get(path, {"next": "https://invalid.example" + target})
                self.assertIsNone(plain.context.get("guest_demo_url"))
                if path == "/register/":
                    self.assertContains(plain, 'href="/demo/"')
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False):
            self.assertNotContains(self.client.get("/login/", {"next": target}), 'href="/demo/es/"')

    def test_start_keeps_polish_only_fallback(self):
        with self.settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False, ITALIAN_PILOT_OPEN_TO_LEARNERS=False):
            page = self.client.get("/")
            self.assertContains(page, 'action="/login/"')
            register_page = self.client.get("/register/")
            self.assertContains(register_page, 'href="/demo/"')
            self.assertNotContains(register_page, 'href="/demo/es/"')


class PublicMeetingMissionTests(TestCase):
    url = "/demo/?level=B1&mission=meeting"

    def test_wrong_choice_leads_to_new_example_and_transfer_before_local_writing(self):
        start = self.client.get(self.url)
        self.assertContains(start, "z wtorku na środę")
        retry = self.client.post(self.url, {"step": "0", "answer": "1"})
        self.assertContains(retry, "z czwartku na piątek")
        self.assertContains(retry, "новый день указан неверно")
        self.assertNotContains(retry, 'id="mission-draft"')
        transfer = self.client.post(self.url, {"step": "1", "answer": "1"})
        self.assertContains(transfer, "Просмотр квартиры")
        self.assertNotContains(transfer, "В конструкции")
        self.assertNotContains(transfer, 'id="mission-draft"')
        self.assertNotContains(transfer, "dialogue-fragment-1.m4a")
        result = self.client.post(self.url, {"step": "2", "answer": "0"})
        self.assertContains(result, 'id="mission-draft"')
        self.assertContains(result, "przełożyć spotkanie na środę")
        self.assertContains(result, 'href="/register/?next=%2Flesson%2Fb1work-grammar%2F%3Ffrom%3Dmeeting-mission%23meeting-request-example"')
        self.assertContains(result, 'href="/login/?next=%2Flesson%2Fb1work-grammar%2F%3Ffrom%3Dmeeting-mission%23meeting-request-example"')
        self.assertContains(result, "Условное наклонение и формальный регистр")
        self.assertEqual(result["Cache-Control"], "private, no-store")

    def test_correct_first_choice_goes_directly_to_transfer(self):
        result = self.client.post(self.url, {"step": "0", "answer": "0"})
        self.assertContains(result, "z soboty na poniedziałek")
        self.assertNotContains(result, "В конструкции")
        self.assertNotContains(result, "z czwartku na piątek")

    def test_wrong_transfer_answer_returns_to_guided_retry(self):
        result = self.client.post(self.url, {"step": "2", "answer": "1"})
        self.assertContains(result, "В конструкции")
        self.assertContains(result, "z czwartku na piątek")
        self.assertNotContains(result, 'id="mission-draft"')

    def test_writing_screen_offers_listening_with_a_matching_transcript(self):
        self.client.cookies["django_language"] = "en"
        result = self.client.post(self.url, {"step": "2", "answer": "0"})
        self.assertContains(result, "Where are they meeting?")
        self.assertContains(result, "At the station café.")
        self.assertContains(result, "Listen again and focus on the meeting place.")
        self.assertContains(result, "data-listening-replay hidden>Listen again</button>")
        self.assertContains(result, 'role="status" data-listening-error="The recording couldn’t play. Open the transcript below to continue."')
        self.assertContains(result, "mission-listening-check.js")
        self.assertContains(result, "In front of ticket counter number three.")
        self.assertContains(result, "dialogue-fragment-1.m4a")
        self.assertContains(result, "Spotkajmy się o ósmej przed kasą numer trzy.")
        manifest_path = Path(__file__).parent / "domain" / "practice_listening_media.json"
        clip = json.loads(manifest_path.read_text())["clips"]["dialogue-fragment-1"]
        transcript_hash = hashlib.sha256(result.context["listening_transcript"].encode()).hexdigest()
        self.assertEqual(transcript_hash, clip["transcript_sha256"])

    def test_writing_screen_offers_a_separate_unsent_revision_before_the_sample(self):
        self.client.cookies["django_language"] = "en"
        result = self.client.post(self.url, {"step": "2", "answer": "0"})
        self.assertContains(result, "Revise your answer")
        self.assertContains(result, "Phrase the change as a polite request.")
        self.assertContains(result, "Second version of your message")
        html = result.content.decode()
        self.assertLess(html.index('id="mission-draft"'), html.index('id="mission-revision"'))
        self.assertLess(html.index('id="mission-revision"'), html.index("Compare with the example"))
        self.assertNotContains(result, 'name="revision"')

    @patch("polskiflow.lesson_views.load_lesson_draft")
    @patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser("learner", "qa@example.test"))
    def test_meeting_mission_example_preserves_theory_and_resume(self, _auth, load):
        self.client.cookies[ACCESS_COOKIE] = "access"
        path = "/lesson/b1work-grammar/"
        anchor = 'id="meeting-request-example"'
        load.return_value = None
        self.assertNotContains(self.client.get(path), anchor)
        fresh = self.client.get(path, {"from": "meeting-mission"})
        self.assertContains(fresh, anchor)
        self.assertContains(fresh, "Czy moglibyśmy przełożyć spotkanie na czwartek?")
        self.assertContains(fresh, 'name="action" value="start"')
        load.return_value = {"lesson_kind": "grammar", "step_index": 2, "score": 1}
        resumed = self.client.get(path, {"from": "meeting-mission"})
        self.assertContains(resumed, anchor)
        self.assertTrue(resumed.context["resume_practice"])

    def test_existing_signed_resume_links_survive_language_change(self):
        for attempted, answer, expected_step in (("0", "1", 1), ("1", "1", 2), ("2", "0", 3)):
            with self.subTest(step=expected_step):
                result = self.client.post(self.url, {"step": attempted, "answer": answer})
                self.assertContains(result, '<p role="status" tabindex="-1" data-scroll-feedback>')
                resume = signing.dumps(expected_step, salt=RESUME_SALT)
                destination = f"{self.url}&resume={resume}"
                switched = self.client.post("/language/", {"language": "en", "next": destination}, follow=True)
                self.assertEqual(switched.context["step"], expected_step)
                self.assertContains(switched, "Reschedule a meeting")
                self.assertNotContains(switched, '<p role="status" tabindex="-1" data-scroll-feedback>')
                self.assertContains(switched, 'id="mission-draft"', count=int(expected_step == 3))

        invalid = self.client.get(self.url + "&resume=invalid")
        self.assertEqual(invalid.context["step"], 0)
