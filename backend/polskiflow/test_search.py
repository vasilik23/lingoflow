from unittest.mock import patch
from urllib.parse import quote

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import translation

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


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    STUDY_ACCOUNT_SYNC_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
)
class CourseSearchTests(TestCase):
    def setUp(self):
        self.owner = SupabaseUser("33333333-aaaa-4444-bbbb-222222222222", "fixture@example.test", "es")
        self.authenticate = self.enterContext(patch("polskiflow.auth.authenticate_access_token"))
        self.authenticate.return_value = self.owner
        self.client.cookies[ACCESS_COOKIE] = "fixture"
        self.client.cookies["django_language"] = "en"

    def test_spanish_toolbar_search_opens_a_real_lesson_and_never_uses_bookmarks(self):
        with patch("polskiflow.search_views.load_lesson_bookmarks") as bookmarks:
            response = self.client.get(reverse("global-search"), {"q": "cafe", "course": "pl"})
        bookmarks.assert_not_called()
        self.assertContains(response, 'class="mobile-search-shortcut"', count=1)
        self.assertContains(response, "Ordering at a café")
        url = reverse("spanish-cafe-pilot")
        self.assertContains(response, f'href="{url}"')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(response, "Search lesson and reading titles and descriptions in this course.")
        self.assertNotContains(response, 'class="bookmark-icon-button')
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_spanish_can_find_original_reading_and_does_not_change_course(self):
        response = self.client.get(reverse("global-search"), {"q": "  mercado   del barrio ", "level": "A1"})
        url = reverse("spanish-reading-detail", args=["a1-mercado"])
        self.assertContains(response, f'href="{url}"')
        self.assertContains(response, '<h3 lang="es">En el mercado del barrio</h3>', html=True)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(response, "mercado del barrio")
        self.assertNotIn("web_italian_pilot", response.cookies)
        filtered = self.client.get(reverse("global-search"), {"q": "mercado del barrio", "level": "B2"})
        self.assertNotContains(filtered, f'href="{url}"')

    def test_italian_search_uses_owner_bound_selection_and_existing_activity_links(self):
        from polskiflow.italian_pilot import italian_pilot_course

        choice = self.client.post(reverse("study-language-preferences"), {"study_language": "it-pilot"})
        self.assertEqual(choice.status_code, 302)
        course = italian_pilot_course()
        activity_id = next(iter(course.activities))
        with translation.override("en"):
            query = course.title_for(activity_id)
        response = self.client.get(reverse("global-search"), {"q": query, "course": "es"})
        url = reverse("italian-pilot-activity", args=[activity_id])
        self.assertContains(response, f'href="{url}"')
        self.assertContains(response, "Search activity titles in this course.")
        with patch("polskiflow.package_course_views._rows", return_value={}):
            self.assertEqual(self.client.get(url).status_code, 200)

        self.authenticate.return_value = SupabaseUser(
            "44444444-bbbb-4444-aaaa-333333333333", "other@example.test", "es",
        )
        other = self.client.get(reverse("global-search"), {"q": query, "course": "it-pilot"})
        self.assertNotContains(other, f'href="{url}"')

        self.authenticate.return_value = self.owner
        with override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=False, ITALIAN_PILOT_OWNER_ID=""):
            closed = self.client.get(reverse("global-search"), {"q": query, "course": "it-pilot"})
            self.assertNotContains(closed, f'href="{url}"')
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_empty_for_active_course_returns_to_learn_without_changing_course(self):
        self.client.cookies["django_language"] = "pl"
        response = self.client.get(reverse("global-search"), {"q": "unlikely-no-match"})
        self.assertContains(response, "Wyszukujemy po tytułach i opisach lekcji i tekstów w tym kursie.")
        self.assertContains(response, f'href="{reverse("learn-hub")}">Otwórz kurs')
        self.assertNotContains(response, f'href="{reverse("course")}">')
