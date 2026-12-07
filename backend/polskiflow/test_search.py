from unittest.mock import patch
from urllib.parse import quote

from django.test import TestCase

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.catalog_search import search_learning_catalog
from polskiflow.learning.models import Course, Lesson, ReadingText, Topic


class GlobalSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        course = Course.objects.create(id="search-a2", title="A2", level="A2", position=1)
        topic = Topic.objects.create(
            id="search-travel",
            course=course,
            title="Путешествия по Польше",
            description="Экспедиция, транспорт и гостиница",
            emoji="🧳",
            position=0,
        )
        Lesson.objects.create(
            id="search-tickets",
            topic=topic,
            kind="words",
            title="Bilety i perony",
            plan_title="Билеты и вокзал",
            subtitle="A2",
            description="покупаем билет для экспедиции",
            minutes=8,
            emoji="🚆",
        )
        ReadingText.objects.create(
            id="search-weekend",
            topic=topic,
            title="Weekend w Krakowie",
            description="короткий рассказ об экспедиции",
            level="A2",
            paragraphs=["Tekst"],
            emoji="📖",
        )
        Topic.objects.create(
            id="search-hidden",
            course=course,
            title="Скрытые путешествия",
            is_active=False,
            position=1,
        )

    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("user-1", "a@example.com"),
        )
        auth.start()
        self.addCleanup(auth.stop)

    def test_search_finds_active_topics_lessons_and_readings(self):
        result = search_learning_catalog("экспедици")

        self.assertEqual([item["id"] for item in result["topics"]], ["search-travel"])
        self.assertEqual([item["id"] for item in result["lessons"]], ["search-tickets"])
        self.assertEqual([item["id"] for item in result["readings"]], ["search-weekend"])
        self.assertEqual(result["total"], 3)

    def test_view_renders_grouped_results_and_navigation_entries(self):
        response = self.client.get("/search/?q=экспедици")

        self.assertContains(response, "Путешествия по Польше")
        self.assertContains(response, "Билеты и вокзал")
        self.assertContains(response, "Weekend w Krakowie")
        self.assertContains(response, 'href="/course/?level=A2&amp;show=search-travel#topic-search-travel"')
        self.assertContains(response, 'href="/lesson/search-tickets/"')
        self.assertContains(response, 'href="/reading/search-weekend/"')
        self.assertContains(response, 'href="/search/"')
        self.assertContains(response, "Поиск по приложению")

    def test_short_and_unknown_queries_have_honest_states(self):
        short = self.client.get("/search/?q=я")
        missing = self.client.get("/search/?q=несуществующийзапрос")

        self.assertContains(short, "Можно начать с этого")
        self.assertContains(missing, "Ничего не найдено")

    def test_search_requires_authentication(self):
        self.client.cookies.clear()
        self.assertRedirects(
            self.client.get("/search/"),
            "/login/?next=%2Fsearch%2F",
            fetch_redirect_response=False,
        )

    @patch("polskiflow.search_views.load_lesson_bookmarks", return_value={"search-tickets"})
    @patch("polskiflow.saved_views.set_lesson_bookmark", return_value=True)
    def test_mobile_search_has_group_jumps_and_bookmarks_return_to_result(self, save, _bookmarks):
        response = self.client.get("/search/?q=экспедици")
        self.assertNotContains(response, "autofocus")
        for group in ("search-topics", "search-lessons", "search-readings"):
            self.assertContains(response, f'href="#{group}"')
            self.assertContains(response, f'id="{group}" tabindex="-1"')
        self.assertContains(response, 'class="bookmark-icon-button is-saved"')
        self.assertContains(response, 'aria-label="Убрать урок «Билеты и вокзал» из сохранённого"')
        target = response.wsgi_request.get_full_path() + "#search-lesson-search-tickets"
        self.assertContains(response, f'value="{target}"')
        bookmark = self.client.post("/lesson/search-tickets/bookmark/", {"saved": "0", "next": target})
        self.assertRedirects(bookmark, target, fetch_redirect_response=False)
        save.assert_called_once_with("access", "user-1", "search-tickets", False)
        self.assertNotContains(self.client.get("/search/?q=Bilety"), 'class="materials-jump search-result-jumps"')

    def test_suggestions_use_the_displayed_interface_language(self):
        for lang, query in (("en", "Travels"), ("pl", "Podróże")):
            with self.subTest(lang=lang):
                self.client.cookies["django_language"] = lang
                response = self.client.get("/search/")
                self.assertContains(response, f'href="?q={quote(query)}">{query}</a>')
