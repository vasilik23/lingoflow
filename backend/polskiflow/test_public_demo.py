from unittest.mock import patch

from django.test import TestCase


class RemovedDemoTests(TestCase):
    def test_demo_routes_are_removed(self):
        for path in ("/demo/", "/demo/en/", "/demo/es/", "/demo/it/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    @patch("polskiflow.auth_views._daily_plan")
    @patch("polskiflow.auth_views.load_latest_lesson_draft")
    def test_guest_root_renders_login_without_demo_links(self, draft, plan):
        response = self.client.get("/")
        self.assertTemplateUsed(response, "auth/form.html")
        self.assertContains(response, 'action="/login/"')
        self.assertContains(response, 'href="/register/"')
        self.assertNotContains(response, "/demo/")
        self.assertNotContains(response, "auth-entry-footer")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        draft.assert_not_called()
        plan.assert_not_called()
        self.assertEqual(self.client.head("/").status_code, 200)
        self.assertEqual(self.client.post("/").status_code, 405)

    def test_start_redirects_to_login(self):
        page = self.client.get("/start/")
        self.assertRedirects(page, "/login/", fetch_redirect_response=False)
