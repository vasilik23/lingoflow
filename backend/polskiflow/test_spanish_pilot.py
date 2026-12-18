from datetime import date
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import SupabaseUser
from polskiflow.spanish_lessons import BY_ID, LESSONS
from polskiflow.spanish_pilot import COOKIE_NAME, COOKIE_SALT, PROGRESS_COOKIE
from polskiflow.study_review_store import StudyRow
from django.core import signing
from django.utils.crypto import salted_hmac

OWNER = "eb3a9699-6dee-4820-9071-1417c2d5a659"
SECOND = "25eff205-50af-46cf-a20d-8701c9a0b6d2"
OUTSIDER = "b62c7fea-64fc-4eee-b39d-9b62750405d7"


@override_settings(
    SPANISH_CAFE_PILOT_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False,
    SPANISH_CAFE_PILOT_USERS=frozenset({OWNER, SECOND}),
    AUTH_COOKIE_SECURE=True,
    SUPABASE_URL="",
    SUPABASE_ANON_KEY="",
)
class SpanishCafePilotTests(TestCase):
    def setUp(self):
        self.url = reverse("spanish-cafe-pilot")
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            side_effect=lambda token: SupabaseUser(token, "learner@example.test"),
        )
        self.addCleanup(auth.stop)
        auth.start()

    def get(self, phase="", user=OWNER, client=None):
        target = self.url + (f"?phase={phase}" if phase else "")
        return (client or self.client).get(target, HTTP_AUTHORIZATION=f"Bearer {user}")

    def post(self, action, answer="", phase="", user=OWNER):
        target = self.url + (f"?phase={phase}" if phase else "")
        return self.client.post(target, {"action": action, "answer": answer},
                                HTTP_AUTHORIZATION=f"Bearer {user}")

    def finish_and_save(self, user=OWNER):
        self.assert_phase(self.post("finish", phase="write", user=user), "done")
        return self.post("save", phase="done", user=user)

    def assert_phase(self, response, phase):
        self.assertRedirects(response, self.url + f"?phase={phase}", fetch_redirect_response=False)

    @override_settings(SPANISH_CAFE_PILOT_ENABLED=False)
    def test_flag_disabled_for_everyone(self):
        self.assertEqual(self.get().status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    @override_settings(
        SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
        SPANISH_CAFE_PILOT_ENABLED=False,
        SPANISH_CAFE_PILOT_USERS=frozenset(),
    )
    def test_open_release_accepts_any_signed_in_learner_but_not_guests(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertContains(self.get(user=OUTSIDER), "Пробный урок")
        self.assert_phase(self.finish_and_save(user=OUTSIDER), "done")
        self.assert_phase(self.get("done"), "write")
        self.assertContains(self.get("done", user=OUTSIDER), "Фраза сохранена")

    def test_requires_an_allowlisted_signed_in_user(self):
        self.assertRedirects(self.client.get(self.url),
                             f"{reverse('login')}?next=%2Fpilot%2Fes%2Fa1%2Fcafe%2F",
                             fetch_redirect_response=False)
        self.assertEqual(self.get(user=OUTSIDER).status_code, 404)
        response = self.get()
        self.assertContains(response, "Hola, ¿qué te pongo?")
        self.assertContains(response, 'data-spanish-rate="0.72"')
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIn("noindex", response.headers["X-Robots-Tag"])

    def test_only_successful_finish_with_valid_receipt_returns_fragment(self):
        receipt = "a" * 32
        self.assertContains(self.get("write"), 'name="finish_receipt"')
        self.assertRedirects(
            self.client.post(
                self.url + "?phase=write", {"action": "finish", "finish_receipt": receipt},
                HTTP_AUTHORIZATION=f"Bearer {OWNER}",
            ),
            self.url + "?phase=done#finished-" + receipt, fetch_redirect_response=False,
        )
        self.assert_phase(self.post("save", phase="done"), "done")
        self.assert_phase(
            self.client.post(
                self.url + "?phase=write", {"action": "finish", "finish_receipt": "invalid#value"},
                HTTP_AUTHORIZATION=f"Bearer {OWNER}",
            ),
            "done",
        )

    def test_mission_wrong_retry_write_save_refresh_and_review_tomorrow(self):
        feedback_focus = '<p role="status" tabindex="-1" data-scroll-feedback>'
        review_link = '<a class="complete-next" href="?phase=done">'
        self.assertNotContains(self.get(), feedback_focus)
        self.assertNotContains(self.get(), review_link)
        self.assert_phase(self.post("start", "1"), "retry")
        self.assertContains(self.get("retry"), "Как заказать чай с лимоном?")
        self.assertContains(self.get("retry"), feedback_focus)
        self.assert_phase(self.post("retry", "0", "retry"), "retry-again")
        self.assertContains(self.get("retry-again"), feedback_focus + "Подсказка:")
        self.assert_phase(self.post("retry", "1", "retry-again"), "write")
        self.assertContains(self.get("write"), "Un té y un vaso de agua, por favor.")
        self.assertContains(self.get("write"), feedback_focus)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 2)):
            saved = self.finish_and_save()
            self.assert_phase(saved, "done")
            cookie = next(c for k, c in saved.cookies.items() if k.startswith(PROGRESS_COOKIE))
            self.assertEqual(cookie["path"], "/")
            self.assertTrue(cookie["secure"])
            self.assertTrue(cookie["httponly"])
            self.assertContains(self.get("done"), "03.12.2026")
            scheduled = self.get()
            self.assertContains(scheduled, review_link, count=1)
            self.assertContains(scheduled, "03.12.2026")
            self.assertNotContains(scheduled, "Пора повторить фразу")
            self.assertFalse(self.post("save", phase="done").cookies)
            self.assertEqual(self.post("reviewed", phase="done").status_code, 400)
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 3)):
            entry = self.get()
            self.assertContains(entry, "Пора повторить фразу")
            self.assertContains(entry, 'href="?phase=done"', count=1)
            self.assertLess(entry.content.index(review_link.encode()), entry.content.index(b'class="public-demo-form"'))
            self.assertContains(self.get("done"), "Пора повторить фразу")
            self.assert_phase(self.post("reviewed", phase="done"), "done")
            self.assertContains(self.get("done"), "04.12.2026")
            self.assertNotContains(self.get(), "Пора повторить фразу")
            self.assertEqual(self.post("reviewed", phase="done").status_code, 400)

    def test_two_accounts_and_polish_route_do_not_share_a_saved_review(self):
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 2)):
            polish_before = self.get_polish_home()
            self.assert_phase(self.finish_and_save(), "done")
            self.assert_phase(self.get("done", user=SECOND), "write")
            with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 4)):
                self.assert_phase(self.finish_and_save(user=SECOND), "done")
                self.assertContains(self.get("done", user=SECOND), "05.12.2026")
            self.assertContains(self.get("done"), "03.12.2026")
            self.assertContains(self.get("done"), f'href="{reverse("home")}"')
            # The existing Polish entry point still reads the same learner stores.
            polish_after = self.get_polish_home()
            for field in ("tasks", "completed_count", "progress_percent"):
                self.assertEqual(polish_before.context[field], polish_after.context[field])
            self.assertNotContains(polish_after, "Un café con leche, por favor.")
            self.assertNotContains(polish_after, "Испанский A1")

    def test_instruction_and_review_follow_interface_language(self):
        for language, title, instruction, retry_hint, write_prompt, saved, review, reviewed in (
            ("pl", "Zamówienie w kawiarni", "Co zamówił klient?",
             "oznacza tu czarną kawę bez mleka", "Poproś o herbatę i szklankę wody.",
             "Zwrot jest zapisany", "Czas powtórzyć zwrot", "Oznacz jako powtórzone"),
            ("en", "Ordering at a café", "What did the customer order?",
             "means black coffee without milk", "Ask for tea and a glass of water.",
             "The phrase is saved for Spanish review", "Time to review the phrase", "Mark as reviewed"),
        ):
            with self.subTest(language=language):
                self.client.cookies.clear()
                self.client.cookies["django_language"] = language
                start = self.get()
                self.assertContains(start, f'<h1 id="cafe-title">{title}</h1>', html=True)
                self.assertContains(start, f"<legend>{instruction}</legend>", html=True)
                self.assertContains(start, 'lang="es" data-es-line><strong>Hola, ¿qué te pongo?</strong>')
                self.assertContains(start, "Un café solo, por favor.")
                retry = self.get("retry")
                self.assertContains(retry, retry_hint)
                self.assertContains(retry, "con limón")
                self.assertContains(self.get("write"), write_prompt)
                with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 2)):
                    self.assert_phase(self.finish_and_save(), "done")
                    self.assertContains(self.get("done"), saved)
                with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 3)):
                    due = self.get("done")
                    self.assertContains(due, review)
                    self.assertContains(due, reviewed)
                    self.assertContains(due, '<p class="review-revealed-phrase" lang="es">Un café con leche, por favor.</p>', html=True)

    def test_finish_leaves_separate_explicit_phrase_save(self):
        self.assert_phase(self.post("start", "0"), "write")
        self.assertContains(self.get("write"), 'value="finish"')
        self.assertNotContains(self.get("write"), 'value="save"')
        self.assertContains(self.get("write"), "Самопроверка")
        self.assert_phase(self.post("finish", phase="write"), "done")
        summary = self.get("done")
        self.assertContains(summary, 'value="save"')
        self.assertContains(summary, "Un café con leche, por favor.")
        self.assertNotContains(summary, "Фраза сохранена")

    def test_lesson_progress_tracks_retry_writing_and_summary_without_changing_actions(self):
        def step(page, number):
            self.assertContains(page, f'<progress class="lesson-step-meter" aria-labelledby="lesson-step-label" value="{number}" max="3"></progress>', html=True)

        step(self.get(), 1)
        self.assert_phase(self.post("start", "1"), "retry")
        step(self.get("retry"), 1)
        self.assert_phase(self.post("start", "0"), "write")
        step(self.get("write"), 2)
        self.assert_phase(self.post("finish", phase="write"), "done")
        step(self.get("done"), 3)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_guest_can_try_a_cafe_question_but_cannot_save(self):
        url = reverse("spanish-guest-demo")
        self.assertContains(self.client.get(url), "Что заказал посетитель?")
        self.assertContains(self.client.post(url, {"answer": "1"}), "Послушай, что заказал посетитель, или открой текст диалога.", status_code=200)
        result = self.client.post(url, {"answer": "0"})
        self.assertContains(result, "Верно!")
        self.assertContains(result, 'href="/register/?course=es"')
        self.assertNotContains(result, "%3Fphase%3Dwrite")
        self.assertNotContains(result, 'name="action"')
        self.assertEqual(self.client.post(url, {"action": "save"}).status_code, 400)
        self.assertFalse(any(key.startswith(PROGRESS_COOKIE) for key in self.client.cookies))

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_guest_demo_shows_unified_steps_and_clean_result_without_phrase_builder(self):
        url = reverse("spanish-guest-demo")
        guest = Client(enforce_csrf_checks=True)
        for locale, retry_label in (
            ("ru", "Попробовать ещё раз"),
            ("pl", "Spróbuj jeszcze raz"),
            ("en", "Try again"),
        ):
            with self.subTest(locale=locale):
                guest.cookies["django_language"] = locale
                start = guest.get(url)
                token = guest.cookies["csrftoken"].value
                wrong = guest.post(url, {"answer": "1", "csrfmiddlewaretoken": token})
                for page in (start, wrong):
                    self.assertContains(page, "public-demo-steps")
                    self.assertNotContains(page, "data-phrase-builder")
                    self.assertNotContains(page, "spanish-phrase-builder.js")
                result = guest.post(url, {"answer": "0", "csrfmiddlewaretoken": token})
                self.assertContains(result, "public-demo-steps")
                self.assertContains(result, "data-trial-first-week")
                self.assertContains(result, retry_label)
                self.assertNotContains(result, "data-phrase-builder")
                self.assertNotContains(result, "spanish-phrase-builder.js")
                self.assertContains(result, "cafe-normal.mp3")
                self.assertContains(result, "cafe-slow.mp3")
                self.assertContains(result, 'class="study-dialogue-transcript"')
                self.assertNotContains(result, 'href="#cafe-draft"')
                self.assertContains(result, 'href="/register/?course=es"')
                self.assertNotContains(result, 'href="/login/?next=')
                self.assertIn("no-store", result["Cache-Control"])
                self.assertEqual(result["X-Robots-Tag"], "noindex, nofollow")
                self.assertFalse(any(key.startswith(PROGRESS_COOKIE) for key in guest.cookies))

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_a1_first_questions_ask_for_a_detail_in_the_dialogue(self):
        for lesson_id, question, correct, option in (
            ("cafe", "Что заказал посетитель?", 0, "Un café con leche, por favor."),
            ("introductions", "Как зовут второго собеседника?", 1, "Pablo"),
            ("directions", "Какое место ищет прохожий?", 2, "La estación"),
            ("shopping", "Что хочет купить посетитель?", 1, "Una barra de pan"),
            ("time-transport", "Во сколько отправляется поезд по словам собеседника?", 0, "A las diez y media"),
        ):
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                path = reverse(lesson.route)
                response = self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {OWNER}")
                self.assertContains(response, f"<legend>{question}</legend>")
                self.assertEqual(len(response.context["choices"]), 3)
                self.assertEqual(response.context["choices"][correct], option)
                self.assertContains(response, '<details class="study-dialogue-transcript">')
                self.assertContains(response, f'{lesson.id}-normal.mp3')
                self.assertContains(response, f'{lesson.id}-slow.mp3')
                accepted = self.client.post(path, {"action": "start", "answer": str(correct)},
                                            HTTP_AUTHORIZATION=f"Bearer {OWNER}")
                self.assertRedirects(accepted, path + "?phase=write", fetch_redirect_response=False)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_other_lessons_run_through_missions_without_reusing_cafe_progress(self):
        ids = ("introductions", "directions", "shopping", "time-transport")
        examples = (
            "Hola, me llamo Marta. Mucho gusto.",
            "Perdona, ¿dónde está el museo?",
            "Quisiera un kilo de manzanas, por favor. ¿Cuánto cuesta?",
            "¿A qué hora sale el autobús? Un billete de ida, por favor.",
        )
        phrases = (
            "Hola, me llamo Ana.",
            "Perdona, ¿dónde está la estación?",
            "Quisiera una barra de pan, por favor.",
            "Un billete de ida, por favor.",
        )
        hdr = {"HTTP_AUTHORIZATION": f"Bearer {OWNER}"}
        for lesson_id, example, phrase in zip(ids, examples, phrases, strict=True):
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                url = reverse(lesson.route)
                correct_start = lesson.correct_answers[0]
                wrong_start = "1" if correct_start == "0" else "0"
                self.assertRedirects(self.client.post(url, {"action": "start", "answer": wrong_start}, **hdr),
                                     url + "?phase=retry", fetch_redirect_response=False)
                self.assertRedirects(self.client.post(url, {"action": "start", "answer": correct_start}, **hdr),
                                     url + "?phase=write", fetch_redirect_response=False)
                self.assertContains(self.client.get(url + "?phase=write", **hdr), example)
                self.assertRedirects(self.client.post(url + "?phase=write", {"action": "finish"}, **hdr),
                                     url + "?phase=done", fetch_redirect_response=False)
                self.assertContains(self.client.get(url + "?phase=done", **hdr), phrase)
                self.assertNotContains(self.client.get(url + "?phase=done", **hdr), "Фраза сохранена")
        self.assert_phase(self.get("done"), "write")

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid", SUPABASE_ANON_KEY="independent-test-key")
    def test_cafe_imports_verified_legacy_review_and_review_advances_account_date(self):
        day = date(2026, 12, 3)
        owner_key = salted_hmac("lingoflow.es.cafe.owner.v1", OWNER, algorithm="sha256").hexdigest()
        cookie_name = f"{COOKIE_NAME}_{owner_key[:24]}"
        # Django's signed-cookie API mixes the cookie name into the salt.
        self.client.cookies[cookie_name] = signing.get_cookie_signer(
            salt=cookie_name + COOKIE_SALT
        ).sign(f"{owner_key}:{day.isoformat()}")
        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=day),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch("polskiflow.study_review_store.import_study_review_due",
                  return_value=StudyRow("cafe", due_on=day)) as import_due,
            patch("polskiflow.study_review_store.complete_study_review",
                  return_value=StudyRow("cafe", due_on=date(2026, 12, 4), last_reviewed_on=day)) as reviewed,
        ):
            self.assert_phase(self.post("reviewed", phase="done"), "done")
        import_due.assert_called_once_with(OWNER, OWNER, "es", "cafe", day, day)
        reviewed.assert_called_once_with(OWNER, OWNER, "es", "cafe", day)

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid", SUPABASE_ANON_KEY="independent-test-key")
    def test_account_finish_and_save_are_separate_and_follow_new_browser(self):
        day = date(2026, 12, 3)
        rows = {}

        def finish(_token, _owner, _language, lesson_id, today):
            rows[lesson_id] = StudyRow(lesson_id, completed_on=today)
            return rows[lesson_id]

        def save(_token, _owner, _language, lesson_id, _today):
            rows[lesson_id] = StudyRow(lesson_id, completed_on=day, due_on=date(2026, 12, 4))
            return rows[lesson_id]

        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=day),
            patch("polskiflow.study_review_store.load_study_rows", side_effect=lambda *args: dict(rows)),
            patch("polskiflow.study_review_store.finish_study_lesson", side_effect=finish) as finish_mock,
            patch("polskiflow.study_review_store.save_study_phrase", side_effect=save) as save_mock,
        ):
            self.assert_phase(self.post("finish", phase="write"), "done")
            self.assertIsNone(rows["cafe"].due_on)
            save_mock.assert_not_called()
            self.assertContains(self.get("done", client=Client()), 'value="save"')
            self.assert_phase(self.post("save", phase="done"), "done")
            self.assertContains(self.get("done", client=Client()), "04.12.2026")
        finish_mock.assert_called_once_with(OWNER, OWNER, "es", "cafe", day)
        save_mock.assert_called_once_with(OWNER, OWNER, "es", "cafe", day)

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid", SUPABASE_ANON_KEY="independent-test-key")
    def test_account_state_is_read_without_a_browser_cookie(self):
        with patch("polskiflow.study_review_store.load_study_rows", return_value={
            "cafe": StudyRow("cafe", completed_on=date(2026, 12, 1), due_on=date(2026, 12, 2))
        }):
            self.assertContains(self.get("done", client=Client()), "Пора повторить фразу")
        with patch("polskiflow.study_review_store.load_study_rows", return_value=None):
            failed = self.post("finish", phase="write")
        self.assertContains(failed, "Не удалось сохранить", status_code=503)
        self.assertFalse(any(key.startswith(PROGRESS_COOKIE) for key in failed.cookies))

    def get_polish_home(self):
        response = self.client.get(reverse("home"), HTTP_AUTHORIZATION=f"Bearer {OWNER}")
        self.assertEqual(response.status_code, 200)
        return response

    def test_tampered_review_is_not_accepted(self):
        self.assert_phase(self.finish_and_save(), "done")
        cookie = next(k for k in self.client.cookies if k.startswith(PROGRESS_COOKIE))
        self.client.cookies[cookie] = self.client.cookies[cookie].value + "tampered"
        self.assert_phase(self.get("done"), "write")

    def test_invalid_submission_and_missing_csrf_do_not_write(self):
        self.assertEqual(self.post("start", "9").status_code, 400)
        self.assert_phase(self.post("start", "0"), "write")
        self.assertEqual(self.post("save").status_code, 400)
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(
            client.post(self.url + "?phase=write", {"action": "save"},
                        HTTP_AUTHORIZATION=f"Bearer {OWNER}").status_code,
            403,
        )

    def test_answer_positions_are_balanced_across_spanish_lessons(self):
        starts = [lesson.correct_answers[0] for lesson in LESSONS]
        retries = [lesson.correct_answers[1] for lesson in LESSONS]
        for answer_key in ("0", "1", "2"):
            self.assertGreaterEqual(starts.count(answer_key), 3)
            self.assertGreaterEqual(retries.count(answer_key), 3)
        for lesson in LESSONS:
            for idx in (0, 1):
                self.assertIn(lesson.correct_answers[idx], {"0", "1", "2"})
                self.assertEqual(len(lesson.choice_groups[idx]), 3)
                self.assertEqual(len(set(lesson.choice_groups[idx])), 3)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_third_option_is_accepted_and_fourth_is_rejected_for_lesson_and_guest_demo(self):
        self.assert_phase(self.post("start", "2"), "retry")
        self.assertEqual(self.post("start", "3").status_code, 400)
        url = reverse("spanish-guest-demo")
        self.assertContains(self.client.post(url, {"answer": "2"}), "Послушай, что заказал посетитель, или открой текст диалога.", status_code=200)
        self.assertEqual(self.client.post(url, {"answer": "3"}).status_code, 400)

    def test_every_spanish_lesson_renders_localized_grammar_and_vocab_reference(self):
        for locale, heading in (
            ("ru", "Слова и грамматика"),
            ("pl", "Słownictwo i gramatyka"),
            ("en", "Vocabulary & grammar"),
        ):
            self.client.cookies["django_language"] = locale
            for lesson in LESSONS:
                with self.subTest(locale=locale, lesson=lesson.id):
                    self.assertTrue(lesson.grammar_note.get(locale))
                    self.assertGreaterEqual(len(lesson.vocab.get(locale, ())), 4)
                    self.assertLessEqual(len(lesson.vocab.get(locale, ())), 5)
                    page = self.client.get(reverse(lesson.route), HTTP_AUTHORIZATION=f"Bearer {OWNER}")
                    self.assertContains(page, '<details class="study-answer study-reference">')
                    self.assertContains(page, f"<summary>{heading}</summary>", html=True)
                    self.assertContains(page, lesson.grammar_note[locale])
                    self.assertContains(page, lesson.vocab[locale][0][0])

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_spanish_progress_counter_displays_once_on_today_in_all_locales(self):
        with patch(
            "polskiflow.auth.authenticate_access_token",
            side_effect=lambda token: SupabaseUser(token, "learner@example.test", "es"),
        ):
            self.assert_phase(self.post("finish", phase="write"), "done")
            for locale, expected in (
                ("ru", "Пройдено 1 из 35 уроков"),
                ("pl", "Ukończono 1 z 35 lekcji"),
                ("en", "1 of 35 lessons completed"),
            ):
                with self.subTest(locale=locale):
                    self.client.cookies["django_language"] = locale
                    today_page = self.client.get(reverse("home"), HTTP_AUTHORIZATION=f"Bearer {OWNER}")
                    self.assertEqual(today_page.context["study_state"]["completed_count"], 1)
                    self.assertEqual(today_page.context["study_state"]["total_lessons"], 35)
                    self.assertContains(today_page, expected)
                    profile_page = self.client.get(reverse("profile"), HTTP_AUTHORIZATION=f"Bearer {OWNER}")
                    self.assertNotContains(profile_page, expected)

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_completed_spanish_lesson_offers_direct_next_lesson_and_polish_switch(self):
        # Polish-mode user visiting Spanish lesson gets an inline switch-to-Spanish form.
        with patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 2)):
            self.assert_phase(self.finish_and_save(), "done")
            polish_view = self.get("done")
            self.assertContains(polish_view, f'action="{reverse("study-language-preferences")}"')
            self.assertContains(polish_view, 'name="study_language" value="es"')
            self.assertContains(polish_view, "Переключиться на испанский")
            self.assertContains(polish_view, f'href="{reverse("home")}"')

        # Spanish-mode user gets a direct next-lesson CTA on done after saving.
        with (
            patch("polskiflow.spanish_pilot.timezone.localdate", return_value=date(2026, 12, 2)),
            patch(
                "polskiflow.auth.authenticate_access_token",
                side_effect=lambda token: SupabaseUser(token, "learner@example.test", "es"),
            ),
        ):
            for locale, label in (("ru", "Следующий урок"), ("pl", "Następna lekcja"), ("en", "Next lesson")):
                with self.subTest(locale=locale):
                    self.client.cookies["django_language"] = locale
                    done = self.get("done")
                    self.assertContains(done, f'href="{reverse("spanish-introductions-pilot")}"')
                    self.assertContains(done, label)
                    self.assertNotContains(done, 'name="study_language" value="es"')

    def test_write_step_includes_empty_draft_guard_copy_in_all_locales(self):
        for locale, notice, button in (
            ("ru", "Поле пока пустое", "Закончить без ответа"),
            ("pl", "Pole jest jeszcze puste", "Zakończ bez odpowiedzi"),
            ("en", "The box is still empty", "Finish without writing"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                page = self.get("write")
                self.assertContains(page, "data-spanish-finish-form")
                self.assertContains(page, notice)
                self.assertContains(page, button)

    def test_spanish_mission_empty_draft_guard_js(self):
        node = shutil.which("node")
        self.assertIsNotNone(node)
        script = Path(__file__).resolve().with_name("test_spanish_mission_guard.cjs")
        completed = subprocess.run([node, str(script)], capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, msg=completed.stderr or completed.stdout)
