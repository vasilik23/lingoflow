from unittest.mock import patch
from django.test import TestCase
from polskiflow.auth import ACCESS_COOKIE, SupabaseUser

class FeedbackTests(TestCase):
    def setUp(self):
        self.client.cookies[ACCESS_COOKIE] = "access"
        auth = patch("polskiflow.auth.authenticate_access_token", return_value=SupabaseUser("user-1", "a@example.com"))
        auth.start(); self.addCleanup(auth.stop)

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    def test_page_is_private_and_available_from_user_menu(self, _load):
        response = self.client.get("/feedback/?from=/lesson/words/")
        self.assertContains(response, "Обратная связь")
        self.assertContains(response, 'value="/lesson/words/"')
        self.assertContains(self.client.get("/help/?from=/"), 'href="/feedback/?from=/"')

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    def test_authenticated_pages_offer_contextual_feedback_link(self, _load):
        response = self.client.get("/course/?level=B1")

        self.assertContains(response, 'href="/help/?from=/course/"')
        self.assertNotContains(response, 'class="feedback-launcher')
        self.assertContains(self.client.get("/help/?from=/course/"), 'href="/feedback/?from=/course/"')

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    def test_help_opens_feedback_with_tabs_and_preserves_origin(self, _load):
        origin = "?from=/reading/"
        response = self.client.get("/help/" + origin)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertContains(response, 'action="/feedback/?from=/reading/"')
        self.assertContains(response, 'value="/reading/"')
        for path, current in (("/help/", "/feedback/"), ("/sources/", "/sources/")):
            with self.subTest(path=path):
                page = self.client.get(path + origin)
                nav = page.content.decode().split('<nav class="help-section-nav', 1)[1].split('</nav>', 1)[0]
                self.assertIn(f'href="{current}{origin}" aria-current="page"', nav)
                self.assertEqual(nav.count('aria-current="page"'), 1)
                self.assertNotIn("/beta/", nav)
                self.assertNotIn("Закрытая beta", nav)
                for target in ("/feedback/", "/sources/"):
                    self.assertIn(f'href="{target}{origin}"', nav)

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    def test_english_reports_label_is_natural(self, _load):
        self.client.cookies["django_language"] = "en"
        self.assertContains(self.client.get("/help/"), "My reports")
        self.assertNotContains(self.client.get("/feedback/"), "My appeals")

    def test_public_sources_does_not_expose_signed_in_help_tabs(self):
        self.client.cookies.clear()
        source = self.client.get("/sources/")
        self.assertEqual(source.status_code, 200)
        self.assertNotContains(source, 'class="help-section-nav')

    @patch(
        "polskiflow.feedback_views.load_feedback",
        return_value=[{"category": "interface", "priority": "blocking", "status": "resolved", "message": "Кнопка перекрывала текст.", "page_url": "/course/"}],
    )
    def test_history_uses_readable_category_and_status_labels(self, _load):
        response = self.client.get("/feedback/")

        self.assertContains(response, "Интерфейс")
        self.assertContains(response, "Исправлено")
        self.assertContains(response, "Не могу продолжить")
        self.assertContains(response, "/course/")

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    @patch("polskiflow.feedback_views.save_feedback", return_value=True)
    def test_valid_feedback_is_owner_scoped(self, save, _load):
        response = self.client.post("/feedback/", {"category": "content", "priority": "high", "message": "В упражнении есть неточный вариант ответа.", "page_url": "/lesson/quiz/"})
        self.assertRedirects(response, "/feedback/?sent=1", fetch_redirect_response=False)
        save.assert_called_once_with("access", "user-1", category="content", priority="high", message="В упражнении есть неточный вариант ответа.", page_url="/lesson/quiz/")

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    @patch("polskiflow.feedback_views.save_feedback")
    def test_invalid_input_never_writes(self, save, _load):
        response = self.client.post("/feedback/", {"category": "other", "message": "short", "page_url": "https://evil.example"})
        self.assertEqual(response.status_code, 400)
        save.assert_not_called()

    @patch("polskiflow.feedback_views.load_feedback", return_value=[])
    @patch("polskiflow.feedback_views.save_feedback")
    def test_invalid_priority_never_writes(self, save, _load):
        response = self.client.post("/feedback/", {"category": "idea", "priority": "urgent", "message": "Предлагаю добавить новый тип упражнения."})
        self.assertEqual(response.status_code, 400)
        save.assert_not_called()

    def test_requires_authentication(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/feedback/").status_code, 302)
