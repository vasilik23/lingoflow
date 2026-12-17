import subprocess
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy

from django.test import SimpleTestCase, TestCase, override_settings

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.learning.models import Course, ReadingText, Topic
from polskiflow.progress_store import DashboardProgress
from polskiflow.reading_views import _tokenize
from polskiflow.domain.reading_glossary_forms import READING_GLOSSARY_FORMS, with_reading_forms


class ReadingTokenizationTests(SimpleTestCase):
    def test_forms_are_scoped_and_never_replace_authoritative_entries(self):
        entries = {"przesłanka": {"translation": "предпосылка", "lemma": "przesłanka"}}
        self.assertNotIn("przesłankę", with_reading_forms(entries, "c11-tekst"))
        self.assertEqual(with_reading_forms({}, "c23-tekst"), {})
        overridden = {**entries, "przesłankę": {"translation": "override"}}
        self.assertEqual(with_reading_forms(overridden, "c23-tekst"), overridden)

    def test_phrases_win_over_words_and_preserve_original_text(self):
        paragraph = "Czytać między wierszami, nie czytać-wcale ani odczytać."
        tokens = _tokenize([paragraph], {
            "czytać": "читать", "czytać między wierszami": "читать между строк",
        })[0]
        self.assertEqual("".join(token["text"] for token in tokens), paragraph)
        selected = [token for token in tokens if token.get("translation")]
        self.assertEqual([token["word"] for token in selected], ["czytać między wierszami"])
        self.assertEqual(selected[0]["text"], "Czytać między wierszami")

    def test_literal_metacharacters_and_invalid_glossary_are_safe(self):
        self.assertEqual(_tokenize(["a+b, ab", None], {"a+b": "сумма"})[0][0]["word"], "a+b")
        self.assertEqual(_tokenize(["Tekst."], None), [[{"text": "Tekst."}]])


class ReadingViewsTests(TestCase):
    def test_reader_audio_and_word_selection_browser_regressions(self):
        result = subprocess.run(
            ["node", str(Path(__file__).with_name("test_reader_audio.cjs"))],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @classmethod
    def setUpTestData(cls):
        course = Course.objects.create(
            id="test-reading-course", title="Тестовое чтение", level="A1"
        )
        short_topic = Topic.objects.create(
            id="test-reading-life", course=course, title="Повседневная жизнь"
        )
        long_topic = Topic.objects.create(
            id="test-reading-travel", course=course, title="Путешествия", position=1
        )
        ReadingText.objects.create(
            id="test-story",
            title="Krótka historia",
            description="Тестовый рассказ",
            level="A1",
            emoji="📖",
            paragraphs=["Ala ma kota. Kot lubi mleko."],
            glossary={
                "kota": {
                    "lemma": "kot",
                    "translation": "кот",
                    "part_of_speech": "существительное",
                },
                "lubi": {
                    "lemma": "lubić",
                    "translation": "любить",
                    "part_of_speech": "глагол",
                },
                "mleko": "молоко",
            },
            topic=short_topic,
        )
        ReadingText.objects.create(
            id="test-long-story",
            title="Długa podróż",
            description="Opowieść kolejowa",
            level="A1",
            minutes=12,
            paragraphs=["Pociąg jedzie daleko."],
            glossary={},
            topic=long_topic,
            position=3,
        )
        ReadingText.objects.create(
            id="test-story-a2", title="Historia A2", description="Уровень A2",
            level="A2", paragraphs=["To jest A2."], glossary={}, position=1,
        )
        ReadingText.objects.create(
            id="test-story-fallback", title="Historia bez poziomu",
            description="Резервный уровень", level="", paragraphs=["Tekst."],
            glossary={}, position=2,
        )

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser(
                "00000000-0000-0000-0000-000000000123", "reader@example.com"
            ),
        )
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)
        self.news_patch = patch(
            "polskiflow.reading_views.latest_official_news", return_value=[]
        )
        self.news_mock = self.news_patch.start()
        self.addCleanup(self.news_patch.stop)

    def test_glossary_carries_translated_language_and_russian_fallback(self):
        for lang, translated, translated_language in (
            ('ru', 'молоко', 'ru'), ('pl', 'mleko', 'pl'), ('en', 'milk', 'en'),
        ):
            with self.subTest(lang=lang):
                self.client.cookies['django_language'] = lang
                page = self.client.get('/reading/test-story/')
                self.assertContains(page, f'data-translation="{translated}" data-translation-lang="{translated_language}"')
                self.assertContains(page, 'data-translation="кот" data-translation-lang="ru"')
                self.assertContains(page, 'data-source-translation="молоко"')
                self.assertContains(page, '<h2 id="selected-word" lang="pl">')

    @patch("polskiflow.reading_views.load_reading_bookmarks", return_value={"test-story"})
    def test_library_can_filter_saved_texts(self, _bookmarks):
        response = self.client.get("/reading/?level=A1&saved=1")
        self.assertContains(response, "Krótka historia")
        self.assertNotContains(response, "Długa podróż")
        self.assertContains(response, "Krótka historia ★")

    def test_library_disclosure_is_closed_and_counts_only_valid_filters(self):
        default = self.client.get("/reading/?level=A1")
        self.assertContains(default, '<details class="reading-filter-disclosure">')
        self.assertNotContains(default, 'reading-filter-reset"')
        response = self.client.get("/reading/?level=A1&q=historia&duration=short&topic=invalid")
        self.assertContains(response, '<details class="reading-filter-disclosure">')
        self.assertContains(response, "Фильтры · 2")
        self.assertContains(response, 'reading-filter-reset" href="?level=A1#texts-title"')
        self.assertContains(response, 'name="q" value="historia"')
        self.assertContains(response, 'option value="short" selected')

    @patch("polskiflow.reading_views.load_reading_bookmarks", return_value=set())
    def test_empty_bookmarks_keeps_level_and_offers_all_texts(self, _bookmarks):
        response = self.client.get("/reading/?level=A2&saved=1")
        self.assertContains(response, '<details class="reading-filter-disclosure">')
        self.assertContains(response, 'name="saved" value="1" checked')
        self.assertContains(response, "Сохранённое · A2")
        self.assertContains(response, "Добавляй тексты в сохранённое во время чтения.")
        self.assertContains(response, 'href="?level=A2#texts-title">Учебные тексты · A2</a>')
        self.assertNotContains(response, "тексты скоро появятся")
        self.assertContains(self.client.get("/reading/?level=A2"), "Historia A2")

    @patch("polskiflow.reading_views.load_reading_bookmarks", return_value=None)
    def test_unavailable_bookmarks_does_not_claim_user_has_none(self, _bookmarks):
        response = self.client.get("/reading/?level=A2&saved=1")
        self.assertContains(response, "Сохранённые материалы временно недоступны")
        self.assertNotContains(response, "Ничего не найдено")

    @patch("polskiflow.reading_views.load_reading_bookmarks", return_value={"test-story"})
    def test_reader_returns_to_exact_catalog_filters(self, _bookmarks):
        query = "level=A1&q=historia&topic=test-reading-life&duration=short&saved=1"
        html_query = query.replace("&", "&amp;")
        library = self.client.get(f"/reading/?{query}")
        self.assertContains(library, f'href="/reading/test-story/?{html_query}"')
        reader = self.client.get(f"/reading/test-story/?{query}")
        self.assertContains(reader, f'href="/reading/?{html_query}#texts-title"')
        self.assertContains(reader, f'name="next" value="/reading/test-story/?{html_query}"')

    def test_direct_reader_uses_text_level_and_ignores_unknown_context(self):
        reader = self.client.get("/reading/test-story-a2/?level=A1&saved=1")
        self.assertContains(reader, 'href="/reading/?level=A2#texts-title"')
        reader = self.client.get(
            "/reading/test-story-a2/?level=A2&topic=unknown&duration=bogus&saved=invalid&next=//invalid.example"
        )
        self.assertContains(reader, 'href="/reading/?level=A2#texts-title"')

    @patch("polskiflow.reading_views.PILOTS", {"test-reading-life": {"reading_id": "test-story"}})
    def test_journey_reader_keeps_journey_back_link_unless_opened_from_catalog(self):
        direct = self.client.get("/reading/test-story/")
        self.assertContains(direct, 'href="/course/topic/test-reading-life/" aria-label="Назад"')
        catalog = self.client.get("/reading/test-story/?level=A1")
        self.assertContains(catalog, 'href="/reading/?level=A1#texts-title" aria-label="Назад"')

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_word_save_keeps_catalog_filters_without_javascript(self, _save_word):
        query = "level=A1&q=historia&saved=1"
        response = self.client.post(
            f"/reading/test-story/save/?{query}",
            {"word": "kota", "translation": "кот"},
        )
        self.assertRedirects(
            response, f"/reading/test-story/?{query}&word=saved#dictionary-status",
            fetch_redirect_response=False,
        )

    @patch("polskiflow.reading_views.set_reading_bookmark", return_value=True)
    def test_bookmark_write_is_csrf_protected_and_owner_scoped(self, save):
        response = self.client.post("/reading/test-story/bookmark/", {"saved": "1"})
        self.assertRedirects(response, "/reading/test-story/", fetch_redirect_response=False)
        save.assert_called_once_with(
            "access", "00000000-0000-0000-0000-000000000123", "test-story", True
        )

    def test_a2_original_readings_keep_self_checks_with_level_settings_in_profile(self):
        library = self.client.get("/reading/?level=A2")
        self.assertNotContains(library, 'class="reading-level-tabs"')
        self.assertNotContains(library, 'href="/settings/?next=%2Freading%2F#profile-course-level"')
        self.assertContains(library, 'name="saved"')
        self.assertEqual(library.context["selected_reading_level"], "A2")

        for text_id, question, answer, lemma in (
            ("a2-paczka-do-wieczora", "Do której godziny można odebrać paczkę?", "Do ósmej wieczorem.", "automat"),
            ("a2-swiatlo-na-klatce", "Gdzie dokładnie nie działa światło?", "Na drugim piętrze w klatce B.", "klatka schodowa"),
        ):
            with self.subTest(text_id=text_id):
                self.assertContains(library, f'href="/reading/{text_id}/?level=A2"')
                self.assertNotContains(self.client.get("/reading/?level=A1"), text_id)
                reader = self.client.get(f"/reading/{text_id}/?level=A2")
                self.assertContains(reader, 'href="/reading/?level=A2#texts-title"')
                self.assertContains(reader, f'lang="pl">{question}</p>')
                self.assertContains(reader, f'lang="pl">{answer}</p>')
                self.assertContains(reader, f'data-lemma="{lemma}"')
                self.assertContains(reader, 'aria-describedby="reading-question-1"')

    def test_library_lists_active_texts(self):
        response = self.client.get("/reading/")

        self.assertContains(response, "Krótka historia")
        self.assertContains(response, "Historia bez poziomu")
        self.assertNotContains(response, "Historia A2")
        self.assertContains(response, "Тестовый рассказ")
        self.assertNotContains(response, "Свежие новости</h2>")
        content = response.content.decode()
        entry = '<a class="card materials-row news-entry" href="/news/">'
        self.assertContains(response, entry, count=1)
        self.assertContains(response, "<strong>Новости на польском</strong>", count=1)
        self.assertLess(content.index(entry), content.index('id="texts-title"'))
        self.news_mock.assert_not_called()
        self.assertNotContains(response, 'href="/dictionary/">Мой словарь →</a>')
        self.assertNotContains(response, 'href="/settings/?next=%2Freading%2F#profile-course-level"')
        self.assertEqual(response.context["selected_reading_level"], "A1")

    def test_library_filters_texts_by_level_and_falls_back_to_a1(self):
        response = self.client.get("/reading/?level=A2")

        self.assertContains(response, "Historia A2")
        self.assertNotContains(response, "Krótka historia")
        self.assertEqual(response.context["selected_reading_level"], "A2")

        response = self.client.get("/reading/?level=unknown")
        self.assertContains(response, "Krótka historia")
        self.assertEqual(response.context["selected_reading_level"], "A1")

    @patch("polskiflow.reading_views.load_dashboard_progress")
    def test_library_defaults_to_profile_level(self, mocked_progress):
        mocked_progress.return_value = DashboardProgress(
            display_name="Czytelnik",
            level="A2",
            streak_days=0,
            completed_lesson_ids=frozenset(),
            available=True,
        )

        response = self.client.get("/reading/")

        self.assertContains(response, "Historia A2")
        self.assertNotContains(response, "Krótka historia")
        self.assertEqual(response.context["selected_reading_level"], "A2")

    @patch("polskiflow.reading_views.load_dashboard_progress")
    def test_library_explicit_level_overrides_profile_level(self, mocked_progress):
        mocked_progress.return_value = DashboardProgress(
            display_name="Czytelnik",
            level="A2",
            streak_days=0,
            completed_lesson_ids=frozenset(),
            available=True,
        )

        response = self.client.get("/reading/?level=A1")

        self.assertContains(response, "Krótka historia")
        self.assertNotContains(response, "Historia A2")

    @patch("polskiflow.reading_views.load_dashboard_progress")
    def test_library_invalid_level_falls_back_to_profile_level(self, mocked_progress):
        mocked_progress.return_value = DashboardProgress(
            display_name="Czytelnik",
            level="A2",
            streak_days=0,
            completed_lesson_ids=frozenset(),
            available=True,
        )

        response = self.client.get("/reading/?level=unknown")

        self.assertContains(response, "Historia A2")
        self.assertEqual(response.context["selected_reading_level"], "A2")

    def test_legacy_reading_news_category_redirects_to_news_tab(self):
        response = self.client.get("/reading/?category=sport")

        self.assertRedirects(response, "/news/?category=sport", fetch_redirect_response=False)
        self.news_mock.assert_not_called()

    def test_news_tab_filters_by_allowlisted_category(self):
        response = self.client.get("/news/?category=sport")

        self.assertEqual(response.status_code, 200)
        self.news_mock.assert_called_with(category="sport")
        self.assertContains(response, 'href="?category=sport#news-title" aria-current="page"')
        self.assertNotContains(response, 'href="/dictionary/">Мой словарь →</a>')
        self.assertNotContains(response, 'href="/reading/">Учебные тексты →</a>')

        self.client.get("/news/?category=not-a-category")
        self.news_mock.assert_called_with(category=None)

    def test_library_searches_local_text_titles_and_descriptions(self):
        response = self.client.get("/reading/?level=A1&q=KOLEJOWA")

        self.assertContains(response, "Długa podróż")
        self.assertNotContains(response, "Krótka historia")
        self.assertContains(response, "Найдено учебных текстов: <strong>1</strong>")
        self.news_mock.assert_not_called()

    def test_library_filters_by_topic_and_duration(self):
        response = self.client.get(
            "/reading/?level=A1&topic=test-reading-life&duration=short"
        )

        self.assertContains(response, "Krótka historia")
        self.assertNotContains(response, "Długa podróż")
        self.assertContains(response, '<option value="test-reading-life" selected>')
        self.assertContains(response, '<option value="short" selected>')

    def test_library_preserves_search_filters_in_text_links(self):
        response = self.client.get(
            "/reading/?level=A1&q=historia&topic=test-reading-life"
            "&duration=short"
        )

        self.news_mock.assert_not_called()
        self.assertContains(response, "Krótka historia")
        self.assertContains(
            response,
            'href="/reading/test-story/?level=A1&amp;q=historia&amp;topic=test-reading-life&amp;duration=short"',
        )

    def test_news_tab_has_navigation_state_and_source_attribution(self):
        self.news_mock.return_value = [{
            "title": "Wiadomość dnia",
            "url": "https://example.com/news",
            "source": "Przykład",
            "published": "1 września",
            "category": "politics",
            "category_label": "Политика",
        }]

        response = self.client.get("/news/")

        self.assertContains(response, "Новости на польском")
        self.assertContains(response, "Wiadomość dnia")
        self.assertContains(response, "Przykład")
        self.assertContains(response, 'target="_blank" rel="noopener noreferrer"')
        self.assertContains(response, 'href="/learn/" class="nav-link active"')
        self.assertNotContains(response, '<span>Новости</span>')
        self.assertContains(response, 'class="back-button" href="/reading/" aria-label="Учебные тексты"', count=1)
        self.assertContains(response, 'href="/reading/"', count=1)

    def test_news_tab_preserves_unavailable_feed_behavior(self):
        response = self.client.get("/news/")

        self.assertContains(response, "Лента временно недоступна")
        self.assertContains(response, "Читать учебные тексты")

    def test_library_ignores_unknown_reading_filters(self):
        response = self.client.get(
            "/reading/?level=A1&topic=unknown&duration=week"
        )

        self.assertContains(response, "Krótka historia")
        self.assertContains(response, "Długa podróż")
        self.assertNotContains(response, "Подходящих текстов не найдено")

    def test_reader_marks_only_glossary_words_as_interactive(self):
        response = self.client.get("/reading/test-story/")

        self.assertContains(response, 'data-word="kota"')

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_unmatched_phrase_is_available_and_saves_canonical_lemma(self, save_word):
        text = ReadingText.objects.get(pk="test-story")
        text.glossary = {"czytać między wierszami": {
            "lemma": "czytać między wierszami", "translation": "читать между строк",
        }}
        text.save(update_fields=["glossary"])
        response = self.client.get("/reading/test-story/")
        self.assertContains(response, 'class="card reading-glossary"')
        self.assertContains(response, 'data-word="czytać między wierszami"')
        self.assertContains(response, '<details class="card reading-glossary">')
        self.client.post("/reading/test-story/save/", {
            "word": "czytać między wierszami", "translation": "читать между строк", "context": "",
        })
        self.assertEqual(save_word.call_args.args[2:5], ("czytać między wierszami", "читать между строк", ""))

    def test_current_c1_c2_readings_expose_every_glossary_entry(self):
        readings = ReadingText.objects.filter(level__in=["C1", "C2"], is_active=True)
        self.assertEqual(readings.count(), 20)
        for text in readings:
            with self.subTest(text=text.pk):
                response = self.client.get(f"/reading/{text.pk}/")
                words = {token.get("glossary_word", token["word"]) for paragraph in response.context["paragraphs"] for token in paragraph if token.get("translation")}
                words.update(token["word"] for token in response.context["glossary_words"])
                self.assertEqual(words, {surface.strip().casefold() for surface in text.glossary})

    def test_every_reviewed_form_occurs_in_current_reading_and_keeps_meaning(self):
        for text_id, forms in READING_GLOSSARY_FORMS.items():
            text = ReadingText.objects.get(pk=text_id)
            tokens = [token for paragraph in _tokenize(text.paragraphs, text.glossary, text_id) for token in paragraph if token.get("translation")]
            for surface, canonical in forms.items():
                with self.subTest(text=text_id, surface=surface):
                    self.assertIn(canonical, text.glossary)
                    token = next(token for token in tokens if token["word"] == surface)
                    entry = text.glossary[canonical]
                    expected = entry.get("translation") if isinstance(entry, dict) else entry
                    self.assertEqual(token["translation"], expected)
                    self.assertEqual(token["glossary_word"], canonical)

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_reviewed_form_saves_lemma_and_rejects_unreviewed_form(self, save_word):
        text = ReadingText.objects.get(pk="c16-tekst")
        entry = text.glossary["warunek brzegowy"]
        translation = entry.get("translation") if isinstance(entry, dict) else entry
        response = self.client.post("/reading/c16-tekst/save/", {
            "word": "warunków brzegowych", "translation": translation, "context": text.paragraphs[0],
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(save_word.call_args.args[2], "warunek brzegowy")
        response = self.client.post("/reading/c16-tekst/save/", {
            "word": "warunkami brzegowymi", "translation": translation,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(save_word.call_count, 1)

    def test_reader_does_not_offer_stale_audio_for_unpublished_text(self):
        response = self.client.get("/reading/test-story/")
        self.assertNotContains(response, 'data-reading-player')
        self.assertNotContains(response, 'SpeechSynthesisUtterance')

    def test_published_reader_uses_native_file_with_no_script_controls(self):
        response = self.client.get('/reading/pierwszy-dzien-na-kursie/')
        self.assertContains(response, 'data-reading-player controls preload="none" playsinline')
        self.assertContains(response, 'reading-audio.js')
        self.assertContains(response, '<details class="card reader-disclosure reading-audio" data-reading-audio>')
        self.assertContains(response, 'Нейросетевая польская озвучка Piper')

    def test_reader_without_glossary_does_not_show_the_dictionary_hint(self):
        response = self.client.get('/reading/test-long-story/')
        self.assertNotContains(response, 'class="reading-word-hint"')
        self.assertNotContains(response, 'id="word-panel"')

    def test_reader_links_saved_words_to_sm2_practice(self):
        response = self.client.get("/reading/test-story/")

        self.assertContains(response, "Закрепи сохранённую лексику")
        self.assertContains(
            response,
            'href="/dictionary/practice/?source=test-story&amp;mode=lemma"',
        )

    @patch("polskiflow.reading_views.load_collection_summaries", return_value=[{"id": "11111111-1111-4111-8111-111111111112", "name": "Czytanie"}])
    def test_reader_exposes_owned_collection_picker(self, load_collections):
        response = self.client.get("/reading/test-story/")
        self.assertContains(response, 'class="card content-tools reader-tools"')
        self.assertContains(response, "Сохранить и организовать")
        self.assertContains(response, 'id="reading-collection-select"')
        self.assertContains(response, "Czytanie")
        self.assertContains(response, 'action="/collections/add/reading/test-story/"')
        load_collections.assert_called_once_with(
            "access", "00000000-0000-0000-0000-000000000123"
        )

        open_response = self.client.get("/reading/test-story/?collection=added")
        self.assertContains(response, '<details class="card content-tools reader-tools" id="reading-collection">')
        self.assertContains(open_response, 'id="reading-collection" open')
        self.assertContains(open_response, 'Текст добавлен в подборку.')
        self.assertContains(response, 'data-lemma="kot"')
        self.assertContains(response, 'data-translation="кот"')
        self.assertContains(response, 'data-part-of-speech="существительное"')
        self.assertContains(response, 'class="reader-word"', count=3)

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_glossary_word_can_be_saved(self, save_word):
        response = self.client.post(
            "/reading/test-story/save/",
            {"word": "KOTA", "translation": "кот", "context": "Ala ma kota."},
            headers={"HX-Request": "true"},
        )

        self.assertContains(response, "теперь в словаре")
        self.assertContains(
            response,
            'href="/dictionary/practice/?source=test-story&amp;mode=lemma"',
        )
        save_word.assert_called_once_with(
            "access",
            "00000000-0000-0000-0000-000000000123",
            "kot",
            "кот",
            "Ala ma kota.",
            "test-story",
        )

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_glossary_save_redirects_to_full_reader_without_htmx(self, _save_word):
        response = self.client.post(
            "/reading/test-story/save/",
            {"word": "kota", "translation": "кот", "context": "Ala ma kota."},
        )

        self.assertRedirects(
            response,
            "/reading/test-story/?word=saved#dictionary-status",
            fetch_redirect_response=False,
        )
        page = self.client.get(response["Location"])
        self.assertContains(page, "Слово добавлено в словарь")
        self.assertContains(page, 'method="post" action="/reading/test-story/save/"')

    @patch("polskiflow.reading_views.save_personal_word", return_value=True)
    def test_legacy_glossary_value_still_saves_surface_form(self, save_word):
        response = self.client.post(
            "/reading/test-story/save/",
            {"word": "mleko", "translation": "молоко", "context": "Kot lubi mleko."},
            headers={"HX-Request": "true"},
        )

        self.assertEqual(response.status_code, 200)
        save_word.assert_called_once_with(
            "access",
            "00000000-0000-0000-0000-000000000123",
            "mleko",
            "молоко",
            "Kot lubi mleko.",
            "test-story",
        )

    @patch("polskiflow.reading_views.save_personal_word")
    def test_unknown_translation_is_rejected(self, save_word):
        response = self.client.post(
            "/reading/test-story/save/",
            {"word": "kota", "translation": "подменённый перевод"},
        )

        self.assertEqual(response.status_code, 400)
        save_word.assert_not_called()

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_lists_user_words(self, load_words):
        load_words.return_value = [
            {
                "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                "word": "mleko",
                "translation": "молоко",
                "context": "Kot lubi mleko.",
            }
        ]

        response = self.client.get("/dictionary/")

        self.assertContains(response, "mleko")
        self.assertContains(response, "молоко")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_search_matches_visible_language_without_changing_saved_values(self, load_words):
        from django.utils.translation import override
        source = [{"id": "11111111-1111-1111-1111-111111111111", "word": "dorastać",
                   "translation": "взрослеть", "context": "Dorastała w małym mieście."}]
        original = deepcopy(source)
        load_words.return_value = source
        for language, query in (("en", "GROW UP"), ("pl", "dorastać"), ("ru", "взрослеть"),
                                ("en", "взрослеть"), ("en", "DORASTAŁA")):
            self.client.cookies['django_language'] = language
            with override(language):
                response = self.client.get('/dictionary/', {'q': query})
            self.assertEqual(response.context['result_count'], 1)
            self.assertEqual(response.context['words'][0]['translation'], 'взрослеть')
            if language == 'en':
                self.assertEqual(response.context['words'][0]['display_translation'], 'grow up')
                self.assertContains(response, '<span>grow up</span>', html=True)
        self.assertEqual(source, original)
        self.assertNotIn('display_translation', source[0])

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_searches_lemma_translation_and_context(self, load_words):
        load_words.return_value = [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "word": "pociąg",
                "translation": "поезд",
                "context": "Pociąg jedzie do Gdańska.",
                "next_review_date": "2999-01-01",
            },
            {
                "id": "22222222-2222-2222-2222-222222222222",
                "word": "dom",
                "translation": "дом",
                "context": "Wracam wieczorem.",
                "next_review_date": "2999-01-01",
            },
        ]

        for query in ("POCIĄG", "поезд", "gdańska"):
            with self.subTest(query=query):
                response = self.client.get("/dictionary/", {"q": query})
                self.assertContains(response, "pociąg")
                self.assertNotContains(response, ">dom<")
                self.assertContains(response, "Найдено слов:")
                self.assertContains(response, "<strong>1</strong>", html=True)

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_filters_words_by_sm2_due_status(self, load_words):
        load_words.return_value = [
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "word": "dziś",
                "translation": "сегодня",
                "context": "",
                "next_review_date": "2000-01-01",
            },
            {
                "id": "22222222-2222-2222-2222-222222222222",
                "word": "jutro",
                "translation": "завтра",
                "context": "",
                "next_review_date": "2999-01-01",
            },
        ]

        due = self.client.get("/dictionary/?review=due")
        self.assertContains(due, "dziś")
        self.assertNotContains(due, ">jutro<")
        upcoming = self.client.get("/dictionary/?review=upcoming")
        self.assertContains(upcoming, "jutro")
        self.assertNotContains(upcoming, ">dziś<")

    @patch("polskiflow.reading_views.load_personal_words", return_value=None)
    def test_dictionary_does_not_call_unavailable_data_empty(self, _load_words):
        page = self.client.get("/dictionary/")
        self.assertContains(page, 'role="alert"')
        self.assertNotContains(page, "Словарь пока пуст")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_validates_filters_and_caps_query(self, load_words):
        load_words.return_value = []

        response = self.client.get("/dictionary/", {"q": "x" * 100, "review": "other"})

        self.assertEqual(response.context["dictionary_query"], "x" * 80)
        self.assertEqual(response.context["review_filter"], "")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_has_filtered_empty_state_without_hiding_practice(self, load_words):
        load_words.return_value = [
            {
                "id": f"00000000-0000-0000-0000-{index:012d}",
                "word": f"word-{index}",
                "translation": "перевод",
                "context": "",
            }
            for index in range(4)
        ]

        response = self.client.get("/dictionary/?q=missing")

        self.assertContains(response, "Ничего не найдено")
        self.assertContains(response, 'role="search"')
        self.assertContains(response, 'href="/dictionary/practice/"')
        self.assertNotContains(response, "Словарь пока пуст")

    def test_unknown_text_returns_404(self):
        self.assertEqual(self.client.get("/reading/no-story/").status_code, 404)

    def test_a2_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/weekend-kasi-i-pawla/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Проверь понимание текста")
        self.assertContains(response, "5 вопросов · A2")
        self.assertContains(response, 'href="/lesson/weekend-reading-check/"')

        activity = self.client.get("/lesson/weekend-reading-check/")
        self.assertContains(activity, "Dokąd Kasia pojechała po pracy?")
        self.assertContains(activity, "Do Wrocławia")

    def test_travel_reader_links_to_its_comprehension_activity(self):
        response = self.client.get("/reading/plan-wyjazdu-do-gdanska/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/travel-reading-check/"')
        activity = self.client.get("/lesson/travel-reading-check/")
        self.assertContains(activity, "Kiedy Marta i Kuba wyjadą z Krakowa?")
        self.assertContains(activity, "W piątek wieczorem")

    def test_housing_reader_links_to_its_comprehension_activity(self):
        response = self.client.get("/reading/usterka-w-mieszkaniu/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/housing-reading-check/"')
        activity = self.client.get("/lesson/housing-reading-check/")
        self.assertContains(activity, "Jaki problem zauważyła Lena?")
        self.assertContains(activity, "Nie działało ogrzewanie")

    def test_work_reader_links_to_its_comprehension_activity(self):
        response = self.client.get("/reading/pierwszy-tydzien-mai/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/a2work-reading-check/"')
        activity = self.client.get("/lesson/a2work-reading-check/")
        self.assertContains(activity, "Gdzie zaczęła pracować Maja?")

    def test_returns_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/reklamacja-natalii/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/returns-reading-check/"')
        activity = self.client.get("/lesson/returns-reading-check/")
        self.assertContains(activity, "Dlaczego Natalia wróciła do sklepu?")

    def test_medical_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/adam-u-lekarza-i-w-aptece/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/med-reading-check/"')
        activity = self.client.get("/lesson/med-reading-check/")
        self.assertContains(activity, "Jak długo Adam miał objawy?")

    def test_relationships_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/szczera-rozmowa-marty-i-ani/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/rel-reading-check/"')
        self.assertContains(response, 'data-word="przyjaźnią"')
        activity = self.client.get("/lesson/rel-reading-check/")
        self.assertContains(activity, "Dlaczego Marta była rozczarowana?")

    def test_culture_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/wieczor-krotkich-filmow/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/culture-reading-check/"')
        self.assertContains(response, 'data-word="reżyserów"')
        activity = self.client.get("/lesson/culture-reading-check/")
        self.assertContains(activity, "Na jakie wydarzenie poszli Lena i Paweł?")

    def test_institutions_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/natalia-sklada-wniosek/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/lesson/office-reading-check/"')
        self.assertContains(response, 'data-word="ważności"')
        activity = self.client.get("/lesson/office-reading-check/")
        self.assertContains(activity, "Po co Natalia przyszła do urzędu?")

    def test_weather_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/weather-wycieczka-przed-burza/")
        self.assertContains(response, 'href="/lesson/weather-reading-check/"')
        self.assertContains(response, 'data-word="wzgórza"')
        activity = self.client.get("/lesson/weather-reading-check/")
        self.assertContains(activity, "Dokąd pojechali Lena i Kuba?")

    def test_poland_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/poland-maja-odkrywa-torun/")
        self.assertContains(response, 'href="/lesson/poland-reading-check/"')
        self.assertContains(response, 'data-word="przewodniczką"')
        activity = self.client.get("/lesson/poland-reading-check/")
        self.assertContains(activity, "Dokąd pojechała grupa Mai?")

    def test_final_a2_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/a2final-weekend-leny/")
        self.assertContains(response, 'href="/lesson/a2final-reading-check/"')
        self.assertContains(response, 'data-word="kłótni"')
        activity = self.client.get("/lesson/a2final-reading-check/")
        self.assertContains(activity, "Dlaczego Lena pojechała do Torunia?")

    def test_b1_biography_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/bio-droga-joanny/")
        self.assertContains(response, 'href="/lesson/bio-reading-check/"')
        self.assertContains(response, 'data-word="dorastała"')
        activity = self.client.get("/lesson/bio-reading-check/")
        self.assertContains(activity, "Gdzie dorastała Joanna?")

    def test_b1_travel_reader_links_to_comprehension_activity(self):
        response = self.client.get("/reading/b1trip-nieplanowana-przesiadka/")
        self.assertContains(response, 'href="/lesson/b1trip-reading-check/"')
        self.assertContains(response, 'data-word="zdążą"')
        activity = self.client.get("/lesson/b1trip-reading-check/")
        self.assertContains(activity, "Dokąd jechali Marta i Paweł?")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_practice_builds_quiz_from_personal_words(self, load_words):
        load_words.return_value = self._practice_words()

        response = self.client.get("/dictionary/practice/")

        self.assertContains(response, "Выбери перевод")
        self.assertContains(response, "dom")
        self.assertContains(response, "дом")
        self.assertContains(response, "молоко")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_reader_practice_asks_for_lemma_and_scopes_questions_to_text(
        self, load_words
    ):
        words = self._practice_words()
        words[0]["source_text_id"] = "test-story"
        load_words.return_value = words

        response = self.client.get(
            "/dictionary/practice/?source=test-story&mode=lemma"
        )

        self.assertContains(response, "Выбери слово по-польски")
        self.assertContains(response, ">дом<")
        self.assertContains(response, ">dom<")
        self.assertContains(response, "Слово 1 из 1")
        self.assertNotContains(response, ">молоко<")
        self.assertEqual(
            self.client.session["dictionary_practice_word_ids"], ["word-1"]
        )

    @patch("polskiflow.reading_views.load_personal_words")
    def test_reader_practice_has_honest_empty_state_for_unsaved_text(
        self, load_words
    ):
        load_words.return_value = self._practice_words()

        response = self.client.get("/dictionary/practice/?source=test-story")

        self.assertContains(response, "Слова этого текста ещё не сохранены")
        self.assertContains(response, "добавь их в личный словарь")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_reader_practice_keeps_sm2_due_filter(self, load_words):
        words = self._practice_words()
        words[0].update(
            source_text_id="test-story", next_review_date="2999-01-01"
        )
        load_words.return_value = words

        response = self.client.get("/dictionary/practice/?source=test-story")

        self.assertContains(response, "На сегодня всё")
        self.assertNotContains(response, "Выбери слово по-польски")

    def test_reader_practice_rejects_unknown_source(self):
        response = self.client.get("/dictionary/practice/?source=unknown-story")

        self.assertEqual(response.status_code, 404)

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    def test_reader_practice_preserves_scoped_mode_and_updates_sm2(
        self, load_words, _save_completion, save_review
    ):
        words = self._practice_words()
        words[0]["source_text_id"] = "test-story"
        load_words.return_value = words
        session = self.client.session
        session["dictionary_practice_word_ids"] = ["word-1"]
        session["dictionary_practice_mode"] = "lemma"
        session["dictionary_practice_source"] = "test-story"
        session.save()

        response = self._post_practice(
            "/dictionary/practice/step/",
            {
                "action": "next",
                "index": 0,
                "score": 0,
                "selected": 0,
                "quality": "good",
            },
        )

        self.assertContains(
            response,
            'href="/dictionary/practice/?source=test-story&amp;mode=lemma"',
        )
        self.assertEqual(save_review.call_args.args[2], "word-1")
        self.assertEqual(save_review.call_args.args[3].repetitions, 1)

    @patch("polskiflow.reading_views.load_personal_words")
    def test_small_dictionary_starts_an_unrevealed_recall_card(self, load_words):
        load_words.return_value = self._practice_words()[:3]

        response = self.client.get("/dictionary/practice/")

        self.assertContains(response, "Показать ответ")
        self.assertNotContains(response, 'name="choice"')
        self.assertNotContains(response, "To jest dom.")
        self.assertNotContains(response, ">дом<")

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    def test_single_card_reveal_requires_token_then_self_rating_saves_sm2(
        self, load_words, save_completion, save_review
    ):
        word = {**self._practice_words()[0], "id": "00000000-0000-0000-0000-000000000001"}
        load_words.return_value = [word]
        self.assertContains(self.client.get("/dictionary/"), 'href="/dictionary/practice/"')
        start = self.client.get("/dictionary/practice/")
        step = "/dictionary/practice/step/"
        initial = start.context["review_state"]

        early = self.client.post(step, {"action": "next", "quality": "good", "review_state": initial})
        self.assertContains(early, "Эта форма устарела")
        save_review.assert_not_called()

        revealed = self.client.post(step, {"action": "reveal", "review_state": initial})
        self.assertContains(revealed, "Правильный ответ:")
        self.assertContains(revealed, "дом")
        self.assertContains(revealed, 'name="quality" value="good"')
        save_review.assert_not_called()

        result = self.client.post(step, {
            "action": "next", "quality": "good", "review_state": revealed.context["review_state"],
        })
        self.assertContains(result, "Тренировка завершена")
        self.assertEqual(save_review.call_args.args[2], word["id"])
        self.assertEqual(save_review.call_args.args[3].repetitions, 1)
        self.assertEqual(save_completion.call_args.args[-2:], (1, 1))

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    def test_final_card_returns_to_its_entry_point_without_empty_repeat(self, load, _save, _review):
        load.return_value = self._practice_words()[:1]
        step = "/dictionary/practice/step/"
        for origin, target, label, headers in (
            ("today", "/", "К плану на сегодня", {}),
            ("practice", "/practice/#daily-review", "Практика", {"HX-Request": "true"}),
            ("https://example.test", "/dictionary/", "Вернуться в словарь", {}),
        ):
            with self.subTest(origin=origin):
                start = self.client.get("/dictionary/practice/", {"from": origin})
                self.assertContains(start, f'class="back-button" href="{target}"')
                revealed = self.client.post(step, {"action": "reveal", "review_state": start.context["review_state"]})
                done = self.client.post(step, {
                    "action": "next", "quality": "good", "review_state": revealed.context["review_state"],
                }, headers=headers)
                self.assertContains(done, f'<a class="button" href="{target}">{label}</a>', html=True)
                self.assertFalse(done.context["more_due"])
                self.assertNotContains(done, ">Продолжить →</a>")

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    def test_next_batch_only_when_more_words_are_due_and_keeps_origin(self, load, _save, review):
        sample = self._practice_words()[0]
        words = [{**sample, "id": f"word-{index}", "word": f"card {index}"} for index in range(11)]
        load.return_value = words

        def save_word(_token, _owner, word_id, *_):
            next(word for word in words if word["id"] == word_id)["next_review_date"] = "2999-01-01"
            return "saved"

        review.side_effect = save_word
        result = self.client.get("/dictionary/practice/?from=today")
        self.assertEqual(result.context["total"], 10)
        self.assertContains(result, 'href="/dictionary/practice/?mode=lemma&amp;from=today"')
        path = "/dictionary/practice/step/"
        for index in range(10):
            data = {"index": index, "score": index, "review_state": result.context["review_state"]}
            revealed = self.client.post(path, {**data, "action": "reveal"})
            result = self.client.post(path, {
                **data, "action": "next", "quality": "good", "review_state": revealed.context["review_state"],
            })
        self.assertTrue(result.context["more_due"])
        self.assertContains(result, '<a class="button" href="/dictionary/practice/?from=today">Продолжить →</a>', html=True)
        self.assertContains(result, '<a class="button secondary" href="/">К плану на сегодня</a>', html=True)
        remaining = self.client.get(result.context["repeat_url"])
        self.assertEqual(remaining.context["total"], 1)
        self.assertEqual(remaining.context["question"]["id"], "word-10")

    @patch("polskiflow.mistake_views.set_mistake", return_value=True)
    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    def test_words_link_to_remaining_errors_and_return_to_original_screen(self, load, _save, _review, clear):
        load.return_value = self._practice_words()[:1]
        step = "/dictionary/practice/step/"
        mistake = {"lesson_id": "grammar", "question_position": 0}
        stale = {**mistake, "question_position": 999}
        for origin, target, rows in (
            ("today", "/", [stale, mistake]),
            ("practice", "/practice/#daily-review", [mistake]),
            ("today", "/", [stale]),
            ("practice", "/practice/#daily-review", None),
            ("", "/dictionary/", [mistake]),
        ):
            with self.subTest(origin=origin, rows=rows), patch(
                "polskiflow.reading_views.load_mistakes", return_value=rows,
            ) as read, patch("polskiflow.mistake_views.load_mistakes", return_value=rows):
                start = self.client.get("/dictionary/practice/", {"from": origin})
                reveal = self.client.post(step, {
                    "action": "reveal", "review_state": start.context["review_state"],
                })
                done = self.client.post(step, {
                    "action": "next", "quality": "good", "review_state": reveal.context["review_state"],
                }, headers={"HX-Request": "true"})
                self.assertContains(done, f'href="{target}"')
                if not origin or not rows or mistake not in rows:
                    self.assertNotContains(done, '/mistakes/practice/')
                    if not origin:
                        read.assert_not_called()
                    continue
                href = "/mistakes/practice/?from=" + origin
                self.assertContains(done, f'<a class="button" href="{href}">Работа над ошибками →</a>', html=True)
                page = self.client.get(href)
                self.assertEqual(page.context["remaining"], 1)
                self.assertContains(page, f'class="back-button" href="{target}"')
                finish = self.client.post(href, {
                    "state": page.context["state"], "choice": page.context["question"].correct,
                })
                self.assertContains(finish, f'class="compact-button" href="{target}"')
                self.assertEqual(finish.context["remaining"], 0)

    @patch("polskiflow.reading_views.load_personal_words", return_value=[])
    def test_empty_reader_practice_returns_to_text_and_can_switch_to_translation(self, _load):
        start = self.client.get("/dictionary/practice/?source=test-story&from=today")
        self.assertEqual(start.context["mode"], "lemma")
        self.assertContains(start, '<a class="button" href="/reading/test-story/">Вернуться к тексту</a>', html=True)
        translation = self.client.get(start.context["mode_urls"]["translation"])
        self.assertEqual(translation.context["mode"], "translation")
        self.assertEqual(translation.context["return_url"], "/reading/test-story/")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_dictionary_practice_shows_finished_when_only_card_is_not_due(self, load_words):
        load_words.return_value = [{**self._practice_words()[0], "next_review_date": "2999-01-01"}]
        response = self.client.get("/dictionary/practice/")
        self.assertContains(response, "На сегодня всё")
        self.assertNotContains(response, "Показать ответ")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_practice_answer_shows_feedback(self, load_words):
        load_words.return_value = self._practice_words()

        response = self._post_practice(
            "/dictionary/practice/step/",
            {"action": "answer", "index": 0, "score": 0, "choice": 0},
        )

        self.assertContains(response, "Верно!")
        self.assertContains(response, "Насколько легко вспомнилось слово?")
        self.assertContains(response, "Трудно")
        self.assertContains(response, "<!doctype html>")
        self.assertContains(response, "Режим тренировки")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_htmx_practice_step_still_returns_only_fragment(self, load_words):
        load_words.return_value = self._practice_words()

        response = self._post_practice(
            "/dictionary/practice/step/",
            {"action": "answer", "index": 0, "score": 0, "choice": 0},
            headers={"HX-Request": "true"},
        )

        self.assertContains(response, "Верно!")
        self.assertNotContains(response, "<!doctype html>")
        self.assertNotContains(response, "Режим тренировки")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_context_practice_accepts_typed_lemma_case_insensitively(self, load_words):
        load_words.return_value = self._practice_words()
        start = self.client.get("/dictionary/practice/?mode=context")
        self.assertContains(start, "В контексте")
        self.assertContains(start, "To jest _____")
        self.assertContains(start, 'name="answer"')

        response = self._post_practice(
            "/dictionary/practice/step/",
            {"action": "answer", "index": 0, "score": 0, "answer": " DOM "},
        )
        self.assertContains(response, "Верно!")
        self.assertContains(response, "Насколько легко вспомнилось слово?")

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.load_personal_words")
    def test_wrong_typed_answer_forces_again_schedule(self, load_words, save_review):
        load_words.return_value = self._practice_words()
        self.client.get("/dictionary/practice/?mode=context")
        self._post_practice(
            "/dictionary/practice/step/",
            {"action": "answer", "index": 0, "score": 0, "answer": "okno"},
        )
        response = self._post_practice(
            "/dictionary/practice/step/",
            {"action": "next", "index": 0, "score": 0, "quality": "easy"},
        )
        self.assertEqual(response.status_code, 200)
        result = save_review.call_args.args[3]
        self.assertEqual(result.repetitions, 0)
        self.assertEqual(result.interval_days, 1)

    @patch("polskiflow.reading_views.load_personal_words")
    def test_context_practice_works_with_one_due_word(self, load_words):
        words = self._practice_words()
        for word in words[1:]:
            word["next_review_date"] = "2999-01-01"
        load_words.return_value = words
        response = self.client.get("/dictionary/practice/?mode=context")
        self.assertContains(response, "Слово 1 из 1")

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.save_lesson_completion", return_value=True)
    @patch("polskiflow.reading_views.load_personal_words")
    @override_settings(FSRS_SCHEDULER_ENABLED=True)
    def test_practice_completion_is_saved(
        self, load_words, save_completion, save_review
    ):
        load_words.return_value = self._practice_words()

        response = self._post_practice(
            "/dictionary/practice/step/",
            {
                "action": "next",
                "index": 3,
                "score": 3,
                "selected": 3,
                "quality": "easy",
            },
        )

        self.assertContains(response, "4 / 4")
        self.assertContains(response, "Результат добавлен")
        save_completion.assert_called_once_with(
            "access",
            "00000000-0000-0000-0000-000000000123",
            "dictionary-practice",
            4,
            4,
        )
        self.assertEqual(save_review.call_args.args[2], "word-4")
        self.assertEqual(save_review.call_args.args[3].repetitions, 1)
        self.assertEqual(save_review.call_args.args[3].ease_factor, 2.4462)
        self.assertEqual(save_review.call_args.args[3].interval_days, 14)

    @patch("polskiflow.reading_views.compare_and_save_personal_word_review", return_value="saved")
    @patch("polskiflow.reading_views.load_personal_words")
    def test_wrong_answer_forces_again_schedule(self, load_words, save_review):
        load_words.return_value = self._practice_words()

        response = self._post_practice(
            "/dictionary/practice/step/",
            {
                "action": "next",
                "index": 0,
                "score": 0,
                "selected": 1,
                "quality": "easy",
            },
        )

        self.assertEqual(response.status_code, 200)
        result = save_review.call_args.args[3]
        self.assertEqual(result.repetitions, 0)
        self.assertEqual(result.interval_days, 1)

    @patch("polskiflow.reading_views.load_personal_words")
    def test_practice_selects_only_due_words(self, load_words):
        words = self._practice_words()
        words[0]["next_review_date"] = "2999-01-01"
        load_words.return_value = words

        response = self.client.get("/dictionary/practice/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, ">dom<")
        self.assertContains(response, "Слово 1 из 3")

    @patch("polskiflow.reading_views.load_personal_words")
    def test_practice_reports_when_no_words_are_due(self, load_words):
        words = self._practice_words()
        for word in words:
            word["next_review_date"] = "2999-01-01"
        load_words.return_value = words

        response = self.client.get("/dictionary/practice/")

        self.assertContains(response, "На сегодня всё")

    def _post_practice(self, path, payload, **kwargs):
        # Older unit fixtures target an individual phase; build its signed snapshot.
        from polskiflow.reading_views import _practice_questions, _practice_context
        from polskiflow.domain.dictionary_review import sign_review
        session = self.client.session
        mode = session.get('dictionary_practice_mode', 'translation')
        source = session.get('dictionary_practice_source', '')
        questions = _practice_questions(self._practice_words(), word_ids=session.get('dictionary_practice_word_ids'), mode=mode)
        index, score = payload.get('index', 0), payload.get('score', 0)
        selected = payload.get('selected') if payload['action'] == 'next' else None
        correct = session.get('dictionary_practice_answer', {}).get('correct')
        context = _practice_context(questions, index, score, selected,
            answered=payload['action'] == 'next', answer_correct=correct)
        state = sign_review('00000000-0000-0000-0000-000000000123', context, mode, source)
        return self.client.post(path, {**payload, 'review_state': state}, **kwargs)

    @staticmethod
    def _practice_words():
        return [
            {"id": "word-1", "word": "dom", "translation": "дом", "context": "To jest dom."},
            {"id": "word-2", "word": "mleko", "translation": "молоко", "context": "Lubię mleko."},
            {"id": "word-3", "word": "chleb", "translation": "хлеб", "context": "Jem chleb."},
            {"id": "word-4", "word": "okno", "translation": "окно", "context": "Otwieram okno."},
        ]


class B1NewReadingRoutesTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        self.auth_patch = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser(
                "00000000-0000-0000-0000-000000000123", "reader@example.com"
            ),
        )
        self.auth_patch.start()
        self.addCleanup(self.auth_patch.stop)

    def test_new_b1_readings_link_to_their_comprehension_lessons(self):
        expectations = (
            ("b1rel-weekend-na-dwa-sposoby", "b1rel-reading-check"),
            ("b1health-maly-krok-kuby", "b1health-reading-check"),
            ("b1media-wiadomosc-ktora-wymagala-sprawdzenia", "b1media-reading-check"),
            ("b1culture-wieczor-z-ksiazka-i-filmem", "b1culture-reading-check"),
            ("b1soc-sasiedzki-ogrod", "b1soc-reading-check"),
            ("b1eco-rzeka-wraca-do-miasta", "b1eco-reading-check"),
            ("b1region-dwa-spojrzenia-na-beskid", "b1region-reading-check"),
            ("b1final-projekt-marty", "b1final-reading-check"),
        )
        for reading_id, lesson_id in expectations:
            with self.subTest(reading_id=reading_id):
                response = self.client.get(f"/reading/{reading_id}/")
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, f'href="/lesson/{lesson_id}/"')
                self.assertContains(response, "Добавить в словарь")
