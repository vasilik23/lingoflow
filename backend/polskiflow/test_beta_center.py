from django.test import SimpleTestCase
from django.urls import reverse


class RetiredBetaTests(SimpleTestCase):
    def test_old_bookmarks_lead_to_help_without_loading_the_closed_checklist(self):
        for origin, target in (
            ("", "/help/"), ("/reading/", "/help/?from=/reading/"),
            ("//example.test", "/help/"), ("https://example.test", "/help/"),
        ):
            with self.subTest(origin=origin):
                response = self.client.get(reverse("beta-center"), {"from": origin})
                self.assertRedirects(response, target, fetch_redirect_response=False)
                self.assertIn("no-store", response["Cache-Control"])

    def test_old_route_is_read_only(self):
        self.assertEqual(self.client.post(reverse("beta-center")).status_code, 405)
