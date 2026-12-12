from datetime import date
from html import escape
from pathlib import Path
from unittest.mock import patch

from django.test import TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.spanish_reading import (
    READINGS,
    READING_AUDIO_MANIFEST,
    reading_audio_urls,
    reading_storage_key,
)
from polskiflow.study_review_store import StudyRow


def _es_user():
    return SupabaseUser(id="user-es-1", email="es@example.com", study_language="es")


def _pl_user():
    return SupabaseUser(id="user-pl-1", email="pl@example.com", study_language="pl")


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_ANON_KEY="anon-key",
)
class SpanishReadingTests(TestCase):
    def _login(self, user):
        self.client.cookies[ACCESS_COOKIE] = "token-123"
        return patch("polskiflow.auth.authenticate_access_token", return_value=user)

    def test_reading_draft_key_is_stable_across_retry_and_scoped_to_account_and_text(self):
        path = "/learn/es/reading/a1-mercado/?level=A1"
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            initial = self.client.get(path)
            key = initial.context["quiz_draft_key"]
            self.assertNotIn(_es_user().id, key)
            self.assertContains(initial, f'data-es-reading-quiz-draft="{key}"')
            self.assertEqual(self.client.get(path + "&attempt=retry").context["quiz_draft_key"], key)
            other = self.client.get("/learn/es/reading/a1-mi-dia/?level=A1")
            self.assertNotEqual(other.context["quiz_draft_key"], key)
        another_user = SupabaseUser(id="user-es-2", email="other@example.com", study_language="es")
        with self._login(another_user), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            self.assertNotEqual(self.client.get(path).context["quiz_draft_key"], key)

    def test_library_lists_readings_and_filters_by_level(self):
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            res = self.client.get("/learn/es/reading/")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(len(res.context["readings"]), len(READINGS))
            self.assertContains(res, "En el mercado del barrio")
            self.assertContains(res, "Cambiar de piso")

            res_a1 = self.client.get("/learn/es/reading/?level=A1")
            self.assertEqual(res_a1.status_code, 200)
            self.assertEqual(len(res_a1.context["readings"]), 8)
            self.assertTrue(all(item["level"] == "A1" for item in res_a1.context["readings"]))

            res_a2 = self.client.get("/learn/es/reading/?level=A2")
            self.assertEqual(res_a2.status_code, 200)
            self.assertEqual(len(res_a2.context["readings"]), 7)
            self.assertTrue(all(item["level"] == "A2" for item in res_a2.context["readings"]))

    def test_new_a2_package_reading_is_discoverable_and_can_be_completed(self):
        slug = "a2-recoger-paquete"
        path = f"/learn/es/reading/{slug}/?level=A2"
        key = reading_storage_key(slug)
        with self._login(_es_user()), patch(
            "polskiflow.study_review_store.load_study_rows", return_value={}
        ), patch("polskiflow.study_review_store.finish_study_lesson") as finish:
            self.assertContains(self.client.get("/learn/es/reading/?level=A2"), f'href="{path}"')
            self.assertNotContains(self.client.get("/learn/es/reading/?level=A1"), slug)
            for lang, label in (
                ("ru", "Забрать посылку в другом магазине"),
                ("pl", "Odbiór paczki w innym sklepie"),
                ("en", "Picking up a package at a different shop"),
            ):
                self.client.cookies["django_language"] = lang
                response = self.client.get(path)
                self.assertContains(response, label)
                self.assertContains(response, "data-es-speech-text")
                self.assertContains(response, "el código de recogida")
                self.assertEqual(len(response.context["reading"]["questions"]), 3)
                self.assertEqual(len(response.context["reading"]["glossary"]), 6)
            result = self.client.post(path, {"q_q1": "1", "q_q2": "0", "q_q3": "2"})
            self.assertTrue(result.context["passed"])
            self.assertContains(result, "data-reading-completed")
            self.assertEqual(finish.call_args.args[-2], key)

    def test_library_counts_only_visible_readings_and_links_the_whole_card(self):
        rows = {}
        for level in ("A1", "A2"):
            stored = reading_storage_key(next(reading.id for reading in READINGS if reading.level == level))
            rows[stored] = StudyRow(lesson_id=stored, completed_on=date(2026, 12, 8))
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            for level in ("", "A1", "A2", "B2"):
                with self.subTest(level=level):
                    response = self.client.get("/learn/es/reading/", {"level": level})
                    visible = [r for r in READINGS if not level or r.level == level]
                    count = sum(reading_storage_key(r.id) in rows for r in visible)
                    self.assertEqual(response.context["completed_count"], count)
                    self.assertEqual(response.context["total_count"], len(visible))
                    self.assertContains(response, f"Прочитано {count} из {len(visible)}")
                    self.assertContains(response, 'class="spanish-reading-card-link"', count=len(visible))
                    self.assertContains(response, 'class="pill is-done"', count=count)
                    item = visible[0]
                    target = f"/learn/es/reading/{item.id}/" + (f"?level={level}" if level else "")
                    if reading_storage_key(item.id) in rows:
                        target += "&from_read=1" if level else "?from_read=1"
                    self.assertContains(response, f'href="{escape(target)}" lang="es" aria-describedby="reading-subtitle-{item.id} reading-meta-{item.id} reading-summary-{item.id}"')
                    self.assertContains(response, f'>{escape(item.title_es)}</a></h2>')
                    self.assertContains(response, f'id="reading-subtitle-{item.id}"')
                    detail = self.client.get(target)
                    self.assertEqual(detail.status_code, 200)
                    suffix = f"?level={level}" if level else ""
                    if reading_storage_key(item.id) in rows:
                        suffix += ("&" if level else "?") + f"at={item.id}#reading-card-{item.id}"
                    self.assertContains(detail, f'href="/learn/es/reading/{escape(suffix)}"')

    def test_library_prioritizes_unread_and_keeps_completed_texts_reachable(self):
        a1 = [reading.id for reading in READINGS if reading.level == "A1"]
        rows = {}
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            first_visit = self.client.get("/learn/es/reading/?level=A1")
            self.assertNotContains(first_visit, "data-spanish-reading-completed")
            for reading_id in a1:
                key = reading_storage_key(reading_id)
                rows[key] = StudyRow(lesson_id=key, completed_on=date(2026, 12, 8))
                response = self.client.get("/learn/es/reading/?level=A1")
                completed = [item["id"] for item in response.context["completed_items"]]
                self.assertIn(reading_id, completed)
                if len(rows) < len(a1):
                    self.assertContains(response, "data-spanish-reading-completed>")
                    self.assertLess(
                        response.content.index(f'data-spanish-reading-card="{a1[-1]}"'.encode()),
                        response.content.index(b"data-spanish-reading-completed"),
                    )
                else:
                    self.assertContains(response, "data-spanish-reading-completed open>")
                    self.assertFalse(response.context["unread_items"])
                self.assertContains(response, f'href="/learn/es/reading/{reading_id}/?level=A1&amp;from_read=1"')

    def test_return_from_completed_reading_restores_card_after_quiz_and_retry(self):
        a1_readings = [reading for reading in READINGS if reading.level == "A1"]
        item, unread = a1_readings[0], a1_readings[1]
        key = reading_storage_key(item.id)
        rows = {key: StudyRow(lesson_id=key, completed_on=date(2026, 12, 8))}
        path = f"/learn/es/reading/{item.id}/?level=A1&from_read=1"
        return_url = f"/learn/es/reading/?level=A1&at={item.id}#reading-card-{item.id}"
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value=rows):
            read = self.client.get(path)
            self.assertContains(read, f'href="{escape(return_url)}"')
            self.assertContains(read, f'action="{escape(path)}"')
            wrong = {f"q_{q.id}": (q.correct + 1) % len(q.options) for q in item.questions}
            result = self.client.post(path, wrong)
            self.assertContains(result, f'href="{escape(return_url)}"')
            self.assertContains(result, f'href="{escape(path)}&amp;attempt=retry#spanish-reading-quiz-title"')
            restored = self.client.get(return_url.split("#")[0])
            self.assertContains(restored, "data-spanish-reading-completed open>")
            self.assertContains(restored, f'id="reading-card-{item.id}"')
            self.assertContains(self.client.get(f"/learn/es/reading/?level=A1&at={unread.id}"),
                                "data-spanish-reading-completed>")
            unread_detail = self.client.get(f"/learn/es/reading/{unread.id}/?level=A1&from_read=1")
            self.assertContains(unread_detail, 'href="/learn/es/reading/?level=A1"')
            self.assertNotContains(unread_detail, "from_read=1")

    def test_library_redirects_polish_mode_and_404_on_unknown_reading(self):
        with self._login(_pl_user()):
            res = self.client.get("/learn/es/reading/")
            self.assertEqual(res.status_code, 302)
            self.assertEqual(res["Location"], "/learn/")

        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
            res = self.client.get("/learn/es/reading/does-not-exist/")
            self.assertEqual(res.status_code, 404)

    def test_reading_detail_localizes_in_ru_pl_en(self):
        for lang, expected in (
            ("ru", "Проверка понимания"),
            ("pl", "Sprawdzenie zrozumienia"),
            ("en", "Comprehension check"),
        ):
            with self.subTest(lang=lang):
                self.client.cookies["django_language"] = lang
                with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value={}):
                    res = self.client.get("/learn/es/reading/a1-mercado/")
                    self.assertEqual(res.status_code, 200)
                    self.assertContains(res, expected)
                    self.assertContains(res, "data-es-speech-player")
                    self.assertContains(res, 'data-voice-locale="es-ES"')

    def test_reading_shows_text_first_and_partial_post_keeps_the_valid_selection(self):
        path = "/learn/es/reading/a1-mercado/?level=A1"
        with (
            self._login(_es_user()),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch("polskiflow.study_review_store.finish_study_lesson") as finish_mock,
        ):
            initial = self.client.get(path)
            initial_html = initial.content.decode()
            self.assertLess(initial_html.index("data-es-speech-text"), initial_html.index("spanish-reading-form"))
            self.assertNotContains(initial, "spanish-reading-reread")
            self.assertNotContains(initial, " checked required>")
            self.assertContains(initial, "spanish-reader-navigation.css")
            self.assertContains(initial, 'href="#spanish-reading-quiz-title"', count=1)
            self.assertContains(initial, 'href="#spanish-reading-text"', count=1)
            self.assertContains(initial, 'id="spanish-reading-quiz-title" tabindex="-1"', count=1)
            self.assertContains(initial, 'id="spanish-reading-text" tabindex="-1"', count=1)
            self.assertNotContains(initial, "data-scroll-feedback")

            partial = self.client.post(path, {"q_q1": "0", "q_q2": "99"})
            self.assertTrue(partial.context["missing_answers"])
            self.assertContains(partial, 'name="q_q1" value="0" checked required')
            self.assertContains(partial, " checked required>", count=1)
            self.assertLess(partial.content.index(b'spanish-reading-form'), partial.content.index(b'data-es-speech-text'))
            self.assertContains(partial, '<details class="exercise-support spanish-reading-reread">')
            self.assertContains(partial, 'role="alert" tabindex="-1" data-scroll-feedback', count=1)
            self.assertNotContains(partial, 'href="#spanish-reading-text"')
            self.assertNotContains(partial, 'href="#spanish-reading-quiz-title"')
            finish_mock.assert_not_called()

    def test_failed_reading_prioritizes_retry_and_preserves_level_context(self):
        path = "/learn/es/reading/a1-mercado/?level=A1"
        with (
            self._login(_es_user()),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch("polskiflow.study_review_store.finish_study_lesson") as finish_mock,
        ):
            res = self.client.post(path, {"q_q1": "1", "q_q2": "0", "q_q3": "0"})
            self.assertFalse(res.context["passed"])
            self.assertContains(res, f'class="compact-button" data-reading-retry href="{path}&amp;attempt=retry#spanish-reading-quiz-title"')
            retry = self.client.get(path + "&attempt=retry")
            self.assertContains(retry, f'method="post" action="{path}" class="spanish-reading-form"')
            self.assertNotContains(retry, " checked required>")
            self.assertNotContains(retry, "data-reading-score")
            self.assertContains(res, '<details class="exercise-support spanish-reading-review spanish-reading-mistakes" open>')
            self.assertContains(res, "data-reading-mistake=", count=3)
            self.assertNotContains(res, "data-reading-correct=")
            self.assertContains(res, 'href="/learn/es/reading/?level=A1"')
            self.assertNotContains(res, res.context["next_reading"]["url"])
            finish_mock.assert_not_called()

    def test_reading_mistakes_show_selected_answer_and_keep_question_number(self):
        path = "/learn/es/reading/a1-mercado/?level=A1"
        with (
            self._login(_es_user()),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch("polskiflow.study_review_store.finish_study_lesson"),
        ):
            result = self.client.post(path, {"q_q1": "0", "q_q2": "0", "q_q3": "1"})
            self.assertTrue(result.context["passed"])
            mistake, = result.context["incorrect_results"]
            self.assertEqual(mistake["number"], 2)
            self.assertEqual(mistake["selected_text"], mistake["options"][0])
            self.assertEqual(mistake["correct_text"], mistake["options"][1])
            self.assertContains(result, 'data-reading-mistake="2"', count=1)
            self.assertContains(result, 'data-reading-correct="1"', count=1)
            self.assertContains(result, 'data-reading-correct="3"', count=1)
            self.assertContains(result, "Твой ответ:", count=1)
            self.assertContains(result, "Правильный ответ:", count=1)
            self.assertLess(result.content.index(b'data-reading-mistake='), result.content.index(b'data-reading-correct='))
            perfect = self.client.post(path, {"q_q1": "0", "q_q2": "1", "q_q3": "1"})
            self.assertNotContains(perfect, "spanish-reading-mistakes")
            self.assertContains(perfect, 'data-reading-correct=', count=3)

    def test_reading_quiz_post_persists_completion_and_keeps_lesson_count_isolated(self):
        storage_key = reading_storage_key("a1-mercado")
        with (
            self._login(_es_user()),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch(
                "polskiflow.study_review_store.finish_study_lesson",
                return_value=StudyRow(lesson_id=storage_key, completed_on=date(2026, 12, 8)),
            ) as finish_mock,
        ):
            res = self.client.post(
                "/learn/es/reading/a1-mercado/",
                {"q_q1": "0", "q_q2": "1", "q_q3": "1"},
            )
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.context["passed"])
            self.assertTrue(res.context["completed"])
            self.assertContains(res, "data-reading-completed")
            self.assertContains(res, 'data-reading-retry href="/learn/es/reading/a1-mercado/?attempt=retry#spanish-reading-quiz-title"')
            retry = self.client.get("/learn/es/reading/a1-mercado/?attempt=retry")
            self.assertContains(retry, 'action="/learn/es/reading/a1-mercado/" class="spanish-reading-form"')
            self.assertContains(retry, "data-reading-completed")
            self.assertNotContains(retry, " checked required>")
            self.assertContains(res, 'data-reading-score tabindex="-1" data-scroll-feedback', count=1)
            self.assertNotContains(res, 'href="#spanish-reading-quiz-title"')
            self.assertContains(res, f'href="{res.context["next_reading"]["url"]}" data-next-reading')
            self.assertContains(res, f'<strong lang="es">{res.context["next_reading"]["title_es"]}</strong>')
            self.assertLess(res.content.index(b'data-reading-score'), res.content.index(b'data-es-speech-text'))
            finish_mock.assert_called_once()
            self.assertEqual(finish_mock.call_args.args[3], storage_key)

        # Remote reading row must not inflate the 13 Spanish lessons count on /learn/
        remote_rows = {storage_key: StudyRow(lesson_id=storage_key, completed_on=date(2026, 12, 8))}
        with self._login(_es_user()), patch("polskiflow.study_review_store.load_study_rows", return_value=remote_rows):
            learn_res = self.client.get("/learn/")
            self.assertEqual(learn_res.status_code, 200)
            self.assertContains(learn_res, "data-spanish-reading-entry")
            self.assertContains(learn_res, 'href="/learn/es/reading/"')
            self.assertEqual(learn_res.context["spanish_reading"]["completed"], 1)
            self.assertEqual(learn_res.context["study_state"]["completed_count"], 0)


    def test_next_reading_skips_completed_and_stays_in_selected_level(self):
        readings = [item for item in READINGS if item.level == "A2"]
        for current, done, expected in (
            (readings[0], readings[1:3], readings[3]),
            (readings[-1], readings[1:-1], readings[0]),
            (readings[-1], readings[:-1], None),
        ):
            with self.subTest(current=current.id, expected=getattr(expected, "id", None)):
                self.client.cookies.clear()
                rows = {
                    reading_storage_key(item.id): StudyRow(
                        lesson_id=reading_storage_key(item.id), completed_on=date(2026, 12, 8),
                    )
                    for item in done
                }
                answers = {f"q_{q['id']}": q["correct"] for q in current.localized()["questions"]}
                with (
                    self._login(_es_user()),
                    patch("polskiflow.study_review_store.load_study_rows", return_value=rows),
                    patch("polskiflow.study_review_store.finish_study_lesson"),
                ):
                    result = self.client.post(f"/learn/es/reading/{current.id}/?level=A2", answers)
                self.assertTrue(result.context["passed"])
                if expected:
                    next_url = f"/learn/es/reading/{expected.id}/?level=A2"
                    self.assertEqual(result.context["next_reading"]["url"], next_url)
                    self.assertContains(result, f'href="{next_url}" data-next-reading')
                else:
                    self.assertIsNone(result.context["next_reading"])
                    self.assertNotContains(result, "data-next-reading")
                    self.assertContains(result, 'href="/learn/es/reading/?level=A2"')


class TodayStreakAndIntroQuizTests(TestCase):
    def test_today_renders_7_day_streak_strip_when_dashboard_available(self):
        user = _pl_user()
        self.client.cookies[ACCESS_COOKIE] = "token-pl"
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=4,
            completed_lesson_ids=frozenset(),
            available=True,
            recent_daily_completion_counts=(0,) * 21 + (0, 1, 0, 2, 1, 1, 1),
        )
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.auth_views.load_today_snapshot", return_value=None),
            patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard),
            patch("polskiflow.auth_views.load_personal_words", return_value=[]),
            patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None),
            patch("polskiflow.auth_views.load_mistakes", return_value=[]),
        ):
            res = self.client.get("/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-today-streak")
            self.assertEqual(res.content.decode().count('class="today-streak-dot '), 5)
            self.assertEqual(res.content.decode().count('class="today-streak-dot"'), 2)
            self.assertContains(res, "<strong>4</strong>")

    def test_today_hides_streak_strip_when_dashboard_unavailable(self):
        user = _pl_user()
        self.client.cookies[ACCESS_COOKIE] = "token-pl"
        dashboard = DashboardProgress(
            display_name="Anna",
            level="A1",
            streak_days=0,
            completed_lesson_ids=frozenset(),
            available=False,
        )
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.auth_views.load_today_snapshot", return_value=None),
            patch("polskiflow.auth_views.load_dashboard_progress", return_value=dashboard),
            patch("polskiflow.auth_views.load_personal_words", return_value=[]),
            patch("polskiflow.auth_views.load_latest_lesson_draft", return_value=None),
            patch("polskiflow.auth_views.load_mistakes", return_value=[]),
        ):
            res = self.client.get("/")
            self.assertEqual(res.status_code, 200)
            self.assertNotContains(res, "data-today-streak")

    def test_guest_home_renders_interactive_mini_quiz_in_all_locales(self):
        for lang, title in (
            ("ru", "Попробуй один вопрос прямо сейчас"),
            ("pl", "Wypróbuj jedno pytanie od razu"),
            ("en", "Try one question right now"),
        ):
            with self.subTest(lang=lang):
                self.client.cookies["django_language"] = lang
                res = self.client.get("/")
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res["Cache-Control"], "private, no-store")
                self.assertContains(res, "data-intro-quiz")
                self.assertContains(res, title)
                self.assertContains(res, 'class="intro-quiz-option"', count=3)
                self.assertContains(res, 'data-correct="true"', count=1)
                self.assertNotContains(res, 'name="answer"')
                self.assertContains(res, "public-example-selected", count=1)

    def test_all_spanish_readings_have_piper_audio_files_and_urls(self):
        self.assertTrue(READING_AUDIO_MANIFEST.is_file())
        audio_dir = READING_AUDIO_MANIFEST.parent
        for reading in READINGS:
            with self.subTest(reading_id=reading.id):
                urls = reading_audio_urls(reading.id)
                self.assertIn("normal", urls)
                self.assertIn("slow", urls)
                self.assertTrue((audio_dir / f"{reading.id}-normal.mp3").is_file())
                self.assertTrue((audio_dir / f"{reading.id}-slow.mp3").is_file())

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_spanish_reading_renders_clickable_glossary_words_and_popup(self):
        self.client.cookies[ACCESS_COOKIE] = "token-es-click"
        user = _es_user()
        with patch("polskiflow.auth.authenticate_access_token", return_value=user):
            res = self.client.get("/learn/es/reading/a1-en-el-cafe/")
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-es-word-popup")
            self.assertContains(res, 'class="es-glossary-word"')
            self.assertContains(res, 'data-es-term="la cuenta"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    def test_spanish_lesson_completion_renders_drill_and_reading_bridge(self):
        self.client.cookies[ACCESS_COOKIE] = "token-es-bridge"
        user = _es_user()
        with (
            patch("polskiflow.auth.authenticate_access_token", return_value=user),
            patch("polskiflow.study_review_store.load_study_rows", return_value={}),
            patch("polskiflow.study_review_store.finish_study_lesson", return_value=None),
        ):
            res = self.client.post("/learn/es/a1/restaurant/?phase=write", {"action": "finish"}, follow=True)
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "data-spanish-lesson-bridge")
            self.assertContains(res, 'href="/practice/es/interactive/a1-restaurant/?from=lesson"')
            self.assertContains(res, res.context["lesson_bridge"]["title"])
            self.assertNotContains(res, "Интерактив по уроку")
            self.assertNotContains(res, "data-bridge-reading")
            drill = self.client.get(res.context["lesson_bridge"]["url"])
            self.assertEqual(drill.context["navigation_section_override"], "learn")
            self.assertContains(drill, "К итогам урока", count=1)
            self.assertNotContains(drill, "Открыть полный урок")
            self.assertNotContains(drill, "Следующее задание")
            back = self.client.get(drill.context["exercise_back_url"])
            self.assertContains(back, "Урок завершён")
            self.assertContains(drill, "data-bridge-reading")
            self.assertContains(drill, 'href="/learn/es/reading/a1-en-el-cafe/?level=A1&amp;origin=drill&amp;origin_id=a1-restaurant&amp;origin_variant=roleplay"')
