from django.test import Client, TestCase, override_settings

from polskiflow.settings import INTERFACE_LANGUAGE_FALLBACK


class PublicLanguageTests(TestCase):
    @override_settings(INTERFACE_LANGUAGE_FALLBACK=INTERFACE_LANGUAGE_FALLBACK)
    def test_device_language_and_english_fallback(self):
        for preference, expected in (
            ("ru-RU", "ru"), ("pl-PL", "pl"), ("en-GB", "en"), ("de-DE,de;q=0.9", "en"), ("", "en"),
        ):
            with self.subTest(preference=preference):
                for path in ("/login/", "/register/"):
                    response = self.client.get(path, headers={"Accept-Language": preference})
                    self.assertContains(response, f'<html lang="{expected}"')
                    self.assertEqual(response.headers["Content-Language"], expected)
                login_button = {"ru": "Войти в LingoFlow", "pl": "Zaloguj się do LingoFlow", "en": "Sign in to LingoFlow"}
                self.assertContains(
                    self.client.get("/login/", headers={"Accept-Language": preference}),
                    login_button[expected],
                )

    def test_language_choice_preserves_route_query_and_applies_to_public_pages(self):
        for path in ('/?source=welcome', '/login/?source=welcome', '/privacy/?source=welcome'):
            for language in ('ru', 'pl', 'en'):
                response = self.client.post('/language/', {'language': language, 'next': path})
                self.assertRedirects(response, path, fetch_redirect_response=False)
                self.assertEqual(response.cookies['django_language'].value, language)
                page = self.client.get(path, headers={"Accept-Language": "en"})
                self.assertContains(page, f'<html lang="{language}"')
                self.assertNotContains(page, 'action="/language/"')
                self.assertNotContains(page, '<select data-theme-select')

    def test_system_choice_resets_explicit_language(self):
        self.client.post("/language/", {"language": "en", "next": "/settings/"})
        response = self.client.post("/language/", {"language": "system", "next": "/settings/"})
        self.assertRedirects(response, "/settings/", fetch_redirect_response=False)
        self.assertEqual(response.cookies["django_language"]["max-age"], 0)
        self.assertContains(self.client.get("/login/", headers={"Accept-Language": "pl"}), '<html lang="pl"')

    def test_language_change_requires_csrf_and_rejects_external_redirect(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/language/', {'language': 'en', 'next': '/privacy/'}).status_code, 403)
        client.get('/login/')
        response = client.post('/language/', {
            'language': 'en', 'next': '/privacy/', 'csrfmiddlewaretoken': client.cookies['csrftoken'].value,
        })
        self.assertRedirects(response, '/privacy/', fetch_redirect_response=False)
        self.assertEqual(self.client.post('/language/', {'language': 'en', 'next': 'https://other.example/'}).headers['Location'], '/')
