from datetime import date, timedelta
from html import escape
import json
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch
from zipfile import ZipFile

from django.core import signing
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.progress_store import DashboardProgress
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS
from polskiflow.word_listen import _AUDIO_DIR, _audio, _choices, daily_word_training
from polskiflow.word_deck_views import _gloss_column
from polskiflow.word_translation import matches_translation


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
                   SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="test-fixture")
class WordListenTests(TestCase):
    def setUp(self):
        self.client.cookies["django_language"] = "ru"
        self.owner = "10000000-0000-4000-8000-000000000001"
        self.patcher = patch("polskiflow.auth.authenticate_access_token")
        self.authenticate = self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def signin(self, course):
        saved = course if course != "it-pilot" else "es"
        self.authenticate.return_value = SupabaseUser(self.owner, "fixture@example.test",
                                                        study_language=saved)
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.client.cookies.pop("web_italian_pilot", None)
        if course == "it-pilot":
            self.assertEqual(self.client.post(reverse("study-language-preferences"),
                                              {"study_language": "it-pilot"}).status_code, 302)

    def test_from_card_through_feedback_and_back_for_all_courses(self):
        for course in COURSE_COLUMNS:
            self.signin(course)
            url = reverse("word-listen", args=(course, "a1", "food"))
            self.assertContains(self.client.get(reverse("word-deck", args=(course, "a1", "food"))),
                                f'href="{url}"')
            first = self.client.get(url, {"from": "today"})
            self.assertContains(first, 'src="data:audio/mpeg;base64,')
            self.assertContains(first, 'name="answer"', count=4)
            self.assertContains(first, 'name="from" value="today"')
            self.assertNotContains(first, 'data-deck-next')
            self.assertIn("no-store", first["Cache-Control"])
            choices = first.context["choices"]
            wrong = self.client.get(url, {"answer": next(choice["id"] for choice in choices if choice["id"] != "1"), "from": "today"})
            self.assertContains(wrong, "Не совсем")
            self.assertContains(wrong, "Правильное значение: <strong>вода</strong>")
            self.assertContains(wrong, '?card=2&amp;from=today')
            right = self.client.get(url, {"answer": "1"})
            self.assertContains(right, '<h3 tabindex="-1" data-scroll-feedback>Верно</h3>', html=True)
            self.assertEqual(self.client.get(url, {"answer": "2"}).status_code, 404)
            self.assertEqual(self.client.get(url, {"card": "-1"}).status_code, 404)
            done = self.client.get(url, {"card": "11", "from": "today"})
            self.assertContains(done, 'href="/">К плану дня')
            self.assertContains(done, "?from=today")
            self.assertNotContains(done, 'data-deck-next')

    def test_feedback_has_one_focus_target_only_after_each_answer(self):
        for course in COURSE_COLUMNS:
            self.signin(course)
            path = reverse("word-listen", args=(course, "a1", "food"))
            question = self.client.get(path)
            self.assertNotContains(question, "data-scroll-feedback")
            wrong_id = next(item["id"] for item in question.context["choices"] if item["id"] != "1")
            checks = (
                self.client.get(path, {"answer": "1"}),
                self.client.get(path, {"answer": wrong_id}),
                self.client.post(path + "?mode=write", {"translation": "вода"}),
                self.client.post(path + "?mode=write", {"translation": "совсем другой ответ"}),
                self.client.post(path + "?mode=write", {"translation": " "}),
            )
            for response in checks:
                self.assertContains(response, 'tabindex="-1" data-scroll-feedback', count=1)
            for response in checks[:-1]:
                self.assertContains(response, 'class="primary-button" data-deck-next', count=1)
            self.assertContains(checks[-1], 'aria-describedby="word-translation-error"')

    def test_other_course_redirect_and_missing_audio_text_fallback(self):
        url = reverse("word-listen", args=("es", "a1", "food"))
        self.assertEqual(self.client.get(url).status_code, 302)
        self.signin("pl")
        self.assertRedirects(self.client.get(url), reverse("word-decks"), fetch_redirect_response=False)
        self.signin("es")
        with patch("polskiflow.word_listen._audio", return_value=""):
            page = self.client.get(url)
            self.assertContains(page, "Звук недоступен")
            self.assertContains(page, '<p lang="es">el agua</p>')
            self.assertContains(page, 'name="answer"', count=4)

    def test_today_has_one_direct_optional_entry_at_each_courses_level(self):
        fixtures = (
            ("pl", "B1", "b1", patch("polskiflow.auth_views._daily_plan", return_value=(
                DashboardProgress("Learner", "B1", 0, frozenset(), True), [], 0, 0, 15, 0,
            ))),
            ("es", "A2", "a2", patch("polskiflow.spanish_pilot.spanish_study_state",
                                     return_value={"preferred_level": "A2"})),
            ("it-pilot", "A1", "a1", patch("polskiflow.package_course_views.load_study_rows", return_value={})),
        )
        self.assertIsNone(daily_word_training("pl", "B2"))
        for course, preferred, level, fixture in fixtures:
            self.signin(course)
            with fixture:
                response = self.client.get(reverse("home"))
            self.assertContains(response, 'data-daily-word-training', count=1)
            url = daily_word_training(course, preferred)["url"]
            self.assertIn(f"/{course}/{level}/", url)
            self.assertContains(response, f'href="{escape(url)}"')
            self.assertContains(response, "5 слов")
            self.assertContains(response, "Слова дня", count=1)
            entry = self.client.get(url)
            self.assertContains(entry, 'name="answer"', count=4)
            self.assertContains(entry, "Карточка 1 / 5")
            self.assertContains(entry, "Этот раунд не меняет очередь повторений.")
            self.assertNotContains(self.client.get(urlsplit(url).path), "data-word-daily-scope")

    def test_daily_rotates_each_theme_and_uses_both_halves_before_repeating(self):
        for level, topics in DECKS.items():
            first_day = date(2026, 12, 11)
            urls = []
            for offset in range(2 * len(topics) + 1):
                with patch("polskiflow.word_listen.timezone.localdate",
                           return_value=first_day + timedelta(days=offset)):
                    urls.append(urlsplit(daily_word_training("es", level)["url"]))
            self.assertEqual(len(set(urls[:-1])), 2 * len(topics))
            self.assertEqual(urls[0], urls[-1])
            for i, url in enumerate(urls[:len(topics)]):
                other_half = urls[i + len(topics)]
                self.assertEqual(url.path, other_half.path)
                self.assertNotEqual(parse_qs(url.query)["batch"], parse_qs(other_half.query)["batch"])

    def test_short_round_preserves_real_words_and_audio_when_switching_modes(self):
        for course in COURSE_COLUMNS:
            with self.subTest(course=course):
                self.signin(course)
                path = reverse("word-listen", args=(course, "a1", "food"))
                link = f"{path}?from=today&batch=2"
                first = self.client.get(link)
                self.assertContains(first, 'name="batch" value="2"')
                self.assertContains(first, "Карточка 1 / 5")
                self.assertEqual(first.context["audio_url"], _audio(course, "a1", "food", 6))
                checked = self.client.get(link + "&answer=6")
                self.assertTrue(checked.context["correct"])
                self.assertContains(checked, "?card=2&amp;from=today&amp;batch=2")
                typed = self.client.post(link + "&mode=write", {"translation": "яйцо"})
                self.assertTrue(typed.context["correct"])
                self.assertEqual(first.context["front"], typed.context["front"])
                self.assertContains(typed, "?card=2&amp;from=today&amp;batch=2&amp;mode=write")
                self.assertContains(self.client.get(link + "&card=5&answer=10"), "Завершить")
                done = self.client.get(link + "&card=6")
                self.assertContains(done, "Тренировка пройдена")
                self.assertContains(done, f'href="{path}">Вся колода')
                self.assertContains(done, 'href="/">К плану дня')
                self.assertNotContains(done, "data-deck-next")
                self.assertContains(self.client.get(path), "Карточка 1 / 10")
                for invalid in ("?batch=1", "?from=today&batch=0", "?from=today&batch=3",
                                "?from=today&batch=1&card=7"):
                    self.assertEqual(self.client.get(path + invalid).status_code, 404, invalid)

    def test_writing_route_prefers_a_translation_and_keeps_today_context(self):
        for course, ui, target, answer in (
            ("pl", "pl", "en", "  THE water!  "),
            ("es", "ru", "ru", "  ВоДа!  "),
            ("it-pilot", "pl", "pl", "  WoDa!  "),
        ):
            with self.subTest(course=course, ui=ui):
                self.signin(course)
                self.client.cookies["django_language"] = ui
                path = reverse("word-listen", args=(course, "a1", "food"))
                link = f"{path}?from=today&mode=write"
                first = self.client.get(link)
                self.assertContains(first, 'name="translation"')
                self.assertContains(first, 'src="data:audio/mpeg;base64,')
                self.assertContains(first, f'id="word-translation" lang="{target}"')
                self.assertNotContains(first, 'name="answer"')
                self.assertContains(self.client.get(reverse("word-deck", args=(course, "a1", "food"))),
                                    f'href="{path}?mode=write"')
                right = self.client.post(link, {"translation": answer, "intent": "check"})
                self.assertTrue(right.context["correct"])
                self.assertIn("no-store", right["Cache-Control"])
                self.assertContains(right, '?card=2&amp;from=today&amp;mode=write')
                self.assertContains(self.client.get(f"{path}?card=2&from=today&mode=write"), 'name="translation"')
                done = self.client.get(f"{path}?card=11&from=today&mode=write")
                self.assertContains(done, "data-word-listen-complete")
                self.assertContains(done, "from=today&amp;mode=write")

    def test_round_reports_score_and_retries_only_missed_positions(self):
        self.signin("pl")
        path = reverse("word-listen", args=("pl", "a1", "food"))
        start = path + "?from=today&batch=1"
        url = start
        missed_positions = (2, 4)
        for pos in range(1, 6):
            page = self.client.get(url)
            options = page.context["choices"]
            answer = (next(option["id"] for option in options if option["id"] != str(pos))
                      if pos in missed_positions else str(pos))
            submitted = self.client.get(url + "&answer=" + answer)
            url = submitted.context["next_url"]
        end = self.client.get(url)
        self.assertContains(end, 'data-deck-score')
        self.assertEqual(end.context["round_score"], 3)
        retry = end.context["round_retry_url"]
        parsed = parse_qs(urlsplit(retry).query)
        self.assertIn("round", parsed)
        self.assertContains(self.client.get(start), "Карточка 1 / 5")
        for pos, original in enumerate(missed_positions, 1):
            page = self.client.get(retry)
            self.assertContains(page, f"Карточка {pos} / 2")
            self.assertEqual(page.context["audio_url"], _audio("pl", "a1", "food", original))
            retry = self.client.get(retry + f"&answer={original}").context["next_url"]
        retried = self.client.get(retry)
        self.assertEqual(retried.context["round_score"], 2)
        self.assertNotContains(retried, "data-deck-retry")
        self.assertEqual(self.client.get(url + "bad").status_code, 404)
        self.owner = "20000000-0000-4000-8000-000000000002"
        self.signin("pl")
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_today_typed_round_scores_eat_in_alias_and_only_retries_takeout(self):
        for course in COURSE_COLUMNS:
            self.signin(course)
            path = reverse("word-listen", args=(course, "a1", "cafe"))
            start = path + "?from=today&batch=2"
            for eat_in_answer, expected_score in (("На месте!", 5), ("на вынос", 4)):
                with self.subTest(course=course, answer=eat_in_answer):
                    url = self.client.get(start).context["write_url"]
                    for answer in ("бутерброд", "апельсиновый сок", "на вынос", eat_in_answer, "я бы хотела"):
                        submitted = self.client.post(url, {"translation": answer, "intent": "check"})
                        self.assertEqual(submitted.status_code, 200)
                        url = submitted.context["next_url"]
                    end = self.client.get(url)
                    self.assertContains(end, f"<strong>{expected_score} / 5</strong>")
                    if expected_score == 5:
                        self.assertNotContains(end, "data-deck-retry")
                        continue
                    self.assertContains(end, "Повторить ошибки")
                    retry = end.context["round_retry_url"]
                    page = self.client.get(retry)
                    self.assertContains(page, "Карточка 1 / 1")
                    self.assertEqual(page.context["audio_url"], _audio(course, "a1", "cafe", 9))
                    result = self.client.post(retry, {"translation": "здесь", "intent": "check"})
                    self.assertTrue(result.context["correct"])
                    self.assertContains(self.client.get(result.context["next_url"]), "<strong>1 / 1</strong>")

    def test_self_check_distinguishes_daily_typed_matches_and_keeps_only_actual_misses(self):
        words = DECKS["a1"]["food"][1]
        for course in COURSE_COLUMNS:
            with self.subTest(course=course):
                self.signin(course)
                path = reverse("word-listen", args=(course, "a1", "food"))
                start = path + "?from=today&batch=1&mode=write"
                first = self.client.post(start, {"intent": "check", "translation": "питьевая вода без добавок"})
                self.assertFalse(first.context["correct"])
                self.assertContains(first, "Мой перевод подходит")
                check_url = first.context["self_next_url"]
                token = parse_qs(urlsplit(check_url).query)["round"][0]
                self.assertEqual(signing.loads(token, salt=f"lingoflow.word-round.v1:{self.owner}:{course}:a1:food:1"),
                                 [[1, 2, 3, 4, 5], ["self-confirmed"]])
                second = self.client.post(check_url, {"intent": "check", "translation": "другое слово"})
                third = self.client.post(second.context["next_url"], {"intent": "reveal"})
                self.assertNotContains(third, "data-deck-self-check")
                url = third.context["next_url"]
                for word in words[3:5]:
                    submitted = self.client.post(url, {"intent": "check", "translation": word[3]})
                    self.assertTrue(submitted.context["correct"])
                    self.assertNotContains(submitted, "data-deck-self-check")
                    url = submitted.context["next_url"]
                result = self.client.get(url)
                self.assertContains(result, "Совпало автоматически: <strong>2 / 5</strong>")
                self.assertContains(result, "По твоей оценке: <strong>1</strong>")
                retry = self.client.get(result.context["round_retry_url"])
                self.assertContains(retry, "Карточка 1 / 2")
                self.assertEqual(retry.context["audio_url"], _audio(course, "a1", "food", 2))
                unscored = self.client.post(path + "?mode=write", {
                    "intent": "check", "translation": "питьевая вода без добавок",
                })
                self.assertNotContains(unscored, "data-deck-self-check")

    def test_common_brief_translations_keep_the_original_meaning(self):
        for candidate, gloss, matches in (
            ("коммунальные платежи", "платежи за коммунальные услуги", True),
            ("коммунальные услуги", "платежи за коммунальные услуги", False),
            ("обратная связь", "обратная связь по работе", True),
            ("инструкция", "обратная связь по работе", False),
            ("на месте", "с собой", False),
        ):
            with self.subTest(candidate=candidate, gloss=gloss):
                self.assertEqual(matches_translation(candidate, gloss, "ru"), matches)

    def test_writing_accepts_known_aliases_compares_unknown_and_checks_input(self):
        self.signin("es")
        url = reverse("word-listen", args=("es", "a2", "shopping")) + "?mode=write"
        self.assertTrue(self.client.post(url, {"translation": "Кассовый чек."}).context["correct"])
        self.assertTrue(matches_translation("счетчик электроэнергии", "электросчётчик", "ru"))
        self.assertFalse(matches_translation("lód", "łódź", "pl"))
        different = self.client.post(url, {"translation": "квитанция <b>тест</b>"})
        self.assertContains(different, "Сверь свой перевод")
        self.assertContains(different, "Перевод в колоде")
        self.assertContains(different, "квитанция &lt;b&gt;тест&lt;/b&gt;")
        self.assertNotContains(different, "Не совсем")
        for value in ("   ", "?!", "x" * 161):
            with self.subTest(value=value):
                invalid = self.client.post(url, {"translation": value})
                self.assertContains(invalid, 'aria-invalid="true"')
                self.assertNotContains(invalid, "Правильное значение")
                self.assertNotContains(invalid, "Перевод в колоде")
        self.assertContains(self.client.post(url, {"intent": "reveal"}), "Перевод в колоде")
        self.assertNotContains(self.client.get(url, {"translation": "чек"}), "Перевод в колоде")
        strict = Client(enforce_csrf_checks=True)
        strict.cookies.update(self.client.cookies)
        self.assertEqual(strict.post(url, {"translation": "чек"}).status_code, 403)

    def test_new_topics_share_audio_in_both_modes_and_accept_natural_answers(self):
        for course in COURSE_COLUMNS:
            self.signin(course)
            for level, topic, answer in (
                ("a1", "cafe", "счёт"),
                ("a2", "medical-visit", "записаться к врачу"),
            ):
                with self.subTest(course=course, topic=topic):
                    url = reverse("word-listen", args=(course, level, topic))
                    position = 2 if topic == "cafe" else 1
                    query = f"?card={position}"
                    choose = self.client.get(url + query)
                    self.assertContains(choose, 'src="data:audio/mpeg;base64,')
                    self.assertEqual(len(choose.context["choices"]), 4)
                    write = self.client.post(url + query + "&mode=write", {"translation": answer})
                    self.assertEqual(choose.context["audio_url"], write.context["audio_url"])
                    self.assertTrue(write.context["correct"])

    def test_correct_slots_are_stable_but_not_identical_across_decks(self):
        schedules = set()
        for topic, (_, words) in DECKS["a1"].items():
            key = f"es:a1:{topic}"
            slots = []
            for pos in range(1, len(words) + 1):
                choices = _choices(words, pos, 3, key)
                self.assertEqual(choices, _choices(words, pos, 3, key))
                self.assertEqual({int(item["id"]) for item in choices},
                                 {pos, *((pos - 1 + gap) % len(words) + 1 for gap in (3, 6, 8))})
                slots.append(next(i for i, option in enumerate(choices) if option["id"] == str(pos)))
            for start in range(0, len(slots) - 3, 4):
                self.assertCountEqual(slots[start:start + 4], (0, 1, 2, 3))
            schedules.add(tuple(slots))
        self.assertGreater(len(schedules), 1)

    def test_all_recordings_match_inventory_and_choices_are_distinct(self):
        manifest = json.loads((_AUDIO_DIR / "manifest.json").read_text())
        for course, column in COURSE_COLUMNS.items():
            with ZipFile(_AUDIO_DIR / f"{course}.zip") as bank:
                self.assertIsNone(bank.testzip())
                expected = {}
                for level, topics in DECKS.items():
                    for topic, (_, words) in topics.items():
                        buckets = set()
                        for pos, word in enumerate(words, 1):
                            clip = f"{level}/{topic}/{pos}.mp3"
                            expected[clip] = word[column]
                            self.assertGreater(len(bank.read(clip)), 1200)
                            for locale in ("ru", "pl", "en"):
                                gloss = _gloss_column(course, locale)
                                choices = _choices(words, pos, gloss, f"{course}:{level}:{topic}")
                                self.assertEqual(len({entry["text"] for entry in choices}), 4)
                                self.assertIn({"id": str(pos), "text": word[gloss]}, choices)
                                buckets.add(next(i for i, entry in enumerate(choices) if entry["id"] == str(pos)))
                        self.assertEqual(buckets, {0, 1, 2, 3})
                self.assertEqual(manifest["clips"][course], expected)
                self.assertCountEqual(bank.namelist(), expected)
