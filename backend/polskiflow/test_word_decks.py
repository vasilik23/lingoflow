from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS, LEVELS


@override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, STUDY_ACCOUNT_SYNC_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
                   SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="test-fixture")
class WordDeckTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = SupabaseUser("10000000-0000-4000-8000-000000000001", "fixture@example.test",
                                 study_language="pl")
        self.client.cookies["django_language"] = "ru"
        patcher = patch("polskiflow.auth.authenticate_access_token", side_effect=lambda _: self.user)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.catalog = reverse("word-decks")

    def sign_in(self, course):
        saved = course if course != "it-pilot" else "es"
        self.user = SupabaseUser(self.user.id, self.user.email, study_language=saved)
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.client.cookies.pop("web_italian_pilot", None)
        if course == "it-pilot":
            self.assertEqual(self.client.post(reverse("study-language-preferences"),
                                              {"study_language": "it-pilot"}).status_code, 302)

    def test_decks_are_discoverable_and_isolated_for_each_course(self):
        self.assertEqual(self.client.get(self.catalog).status_code, 302)
        for course, word, old_url in (
            ("pl", "stół", "/practice/words/es/a1/home/"),
            ("es", "la mesa", "/practice/words/it-pilot/a1/home/"),
            ("it-pilot", "il tavolo", "/practice/words/pl/a1/home/"),
        ):
            with self.subTest(course=course):
                self.sign_in(course)
                with (patch("polskiflow.auth_views.load_dashboard_progress") as dashboard,
                      patch("polskiflow.auth_views.load_personal_words", return_value=[]),
                      patch("polskiflow.auth_views.load_mistakes", return_value=[]),
                      patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}),
                      patch("polskiflow.package_course_views.load_study_rows", return_value={})):
                    dashboard.return_value.level = "A1"
                    with patch("polskiflow.word_deck_views.active_deck_level", return_value="a1"):
                        self.assertContains(self.client.get(reverse("practice-hub")), f'href="{self.catalog}"')
                self.assertRedirects(self.client.get(old_url), self.catalog, fetch_redirect_response=False)
                url = reverse("word-deck", args=(course, "a1", "home"))
                listen_url = reverse("word-listen", args=(course, "a1", "home"))
                with patch("polskiflow.word_deck_views.active_deck_level", return_value="a1"):
                    a1 = self.client.get(self.catalog)
                    self.assertContains(a1, 'href="?training=flashcards"')
                    self.assertContains(a1, 'href="?training=listen"')
                    self.assertContains(a1, 'href="?training=write"')
                    self.assertNotContains(a1, 'href="?level=')
                    a1_flash = self.client.get(f"{self.catalog}?training=flashcards")
                    self.assertContains(a1_flash, 'data-word-topic-picker="flashcards"')
                    self.assertContains(a1_flash, "Работа")
                    self.assertNotContains(a1_flash, "Покупки и возврат")
                    self.assertContains(a1_flash, f'href="{url}"')
                    a1_listen = self.client.get(f"{self.catalog}?training=listen")
                    self.assertContains(a1_listen, f'href="{listen_url}"')
                    a1_write = self.client.get(f"{self.catalog}?training=write")
                    self.assertContains(a1_write, f'href="{listen_url}?mode=write"')
                with patch("polskiflow.word_deck_views.active_deck_level", return_value="a2"):
                    a2 = self.client.get(f"{self.catalog}?training=flashcards")
                    self.assertContains(a2, "Покупки и возврат")
                    self.assertContains(a2, "Транспорт и поездки")
                    self.assertNotContains(a2, "Работа")
                with patch("polskiflow.word_deck_views.active_deck_level", return_value="c1"):
                    c1 = self.client.get(f"{self.catalog}?training=flashcards")
                    self.assertEqual(c1.status_code, 200)
                    self.assertContains(c1, "Право и формальности")
                    if course == "it-pilot":
                        self.assertContains(c1, "data-word-scope")
                    else:
                        self.assertNotContains(c1, "data-word-scope")
                first = self.client.get(url)
                for label in (word, "стол", "Карточка 1 / 10"):
                    self.assertContains(first, label)
                self.assertIn("no-store", first["Cache-Control"])

    def test_card_walkthrough_back_finish_restart_and_level_preservation(self):
        self.sign_in("es")
        url = reverse("word-deck", args=("es", "a2", "transport"))
        self.assertContains(self.client.get(url), 'lang="es">el andén')
        second = self.client.get(url, {"card": "2"})
        self.assertContains(second, 'lang="es">la vía')
        self.assertContains(second, f'href="{url}"')
        self.assertContains(second, f'href="{self.catalog}"')
        self.assertContains(self.client.get(url, {"card": "10"}), "Завершить")
        done = self.client.get(url, {"card": "11"})
        self.assertContains(done, "Колода пройдена")
        self.assertContains(done, f'href="{url}"')
        self.assertNotContains(done, "data-deck-next")
        for value in ("0", "12", "-1", "x", "9999999999999999999999999999999"):
            self.assertEqual(self.client.get(url, {"card": value}).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 405)

    def test_polish_interface_gloss_is_a_definition_for_polish_words(self):
        self.sign_in("pl")
        self.client.cookies["django_language"] = "pl"
        url = reverse("word-deck", args=("pl", "a1", "home"))
        self.assertContains(self.client.get(url), "Mebel z blatem, przy którym można jeść.")
        self.assertContains(self.client.get(url), "Pokaż znaczenie")
        self.sign_in("it-pilot")
        url = reverse("word-deck", args=("it-pilot", "a1", "home"))
        self.assertContains(self.client.get(url), "<p>stół</p>")
        self.assertContains(self.client.get(url), 'lang="it">il tavolo')

    def test_new_topics_and_b1_level_work_in_each_course(self):
        for course, expected_words in (
            ("pl", ("woda", "menu", "apteka", "umówić wizytę", "umowa najmu", "termin wykonania")),
            ("es", ("el agua", "el menú", "la farmacia", "pedir cita", "el contrato de alquiler", "la fecha límite")),
            ("it-pilot", ("l’acqua", "il menù", "la farmacia", "prenotare una visita", "il contratto di locazione", "la scadenza")),
        ):
            self.sign_in(course)
            for (level, topic, title), word in zip((
                ("a1", "food", "Еда и напитки"),
                ("a1", "cafe", "В кафе"),
                ("a2", "pharmacy", "В аптеке"),
                ("a2", "medical-visit", "На приёме у врача"),
                ("b1", "renting", "Аренда жилья"),
                ("b1", "work-planning", "Рабочие задачи и сроки"),
            ), expected_words, strict=True):
                with self.subTest(course=course, level=level, topic=topic):
                    url = reverse("word-deck", args=(course, level, topic))
                    with patch("polskiflow.word_deck_views.active_deck_level", return_value=level):
                        catalog = self.client.get(self.catalog, {"training": "flashcards"})
                        self.assertNotContains(catalog, 'href="?level=')
                        self.assertContains(catalog, f'href="{url}"')
                        self.assertContains(catalog, title)
                    first = self.client.get(url)
                    self.assertContains(first, word)
                    self.assertContains(first, "Карточка 1 / 10")
                    self.assertContains(first, f'href="{self.catalog}"')
                    self.assertContains(self.client.get(url, {"card": "11"}), "Колода пройдена")

    def test_word_decks_exposes_pairs_and_shadowing_drills_for_all_courses(self):
        for course in ("pl", "es", "it-pilot", "en"):
            with self.subTest(course=course):
                self.sign_in(course)
                page = self.client.get(self.catalog)
                self.assertEqual(page.status_code, 200)
                self.assertContains(page, "data-practice-pairs-link")
                self.assertContains(page, "data-practice-shadowing-link")

    def test_italian_extra_vocabulary_levels_are_not_presented_as_courses(self):
        for course in ("it-pilot", "es", "pl"):
            self.sign_in(course)
            for level, topic in (("a1", "cafe"), ("a2", "pharmacy"), ("b1", "renting"), ("c1", "law-admin")):
                show_note = course == "it-pilot" and level in {"c1", "c2"}
                deck = reverse("word-deck", args=(course, level, topic))
                audio = reverse("word-listen", args=(course, level, topic))
                for url in (deck, audio, f"{audio}?mode=write"):
                    with self.subTest(course=course, level=level, url=url):
                        page = self.client.get(url)
                        if show_note:
                            self.assertContains(page, "Курс итальянского сейчас охватывает уровни A1–B2.", count=1)
                        else:
                            self.assertNotContains(page, "data-word-scope")

    def test_every_level_has_complete_topics_with_unique_words(self):
        self.assertEqual(LEVELS, ("A1", "A2", "B1", "B2", "C1", "C2"))
        self.assertEqual(tuple(DECKS), tuple(level.lower() for level in LEVELS))
        self.assertEqual({level: len(topics) for level, topics in DECKS.items()},
                         {"a1": 8, "a2": 8, "b1": 8, "b2": 8, "c1": 3, "c2": 3})
        for column in COURSE_COLUMNS.values():
            words = [row[column].casefold() for topics in DECKS.values() for _, rows in topics.values() for row in rows]
            self.assertEqual(len(set(words)), len(words))
        for level, topics in DECKS.items():
            self.assertGreaterEqual(len(topics), 2)
            for topic, (titles, words) in topics.items():
                with self.subTest(level=level, topic=topic):
                    self.assertEqual(len(titles), 3)
                    self.assertEqual(len(words), 10)
                    self.assertTrue(all(len(row) == 6 and all(row) for row in words))
                    for column in COURSE_COLUMNS.values():
                        self.assertEqual(len({word[column] for word in words}), len(words))
