from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.translation import override

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.learning.templatetags.ui import navigation_section


class LearningNavigationTests(TestCase):
    def test_guest_hub_requires_login(self):
        response = self.client.get('/learn/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)
        response = self.client.get(reverse('study-languages'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('next=%2Flearn%2Flanguages%2F', response.url)

    @patch('polskiflow.auth.authenticate_access_token', return_value=SupabaseUser('fixture', 'fixture@example.test'))
    def test_hub_keeps_old_routes_and_three_primary_destinations(self, auth):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        for lang, label in [('ru', 'Учиться'), ('pl', 'Nauka'), ('en', 'Learn')]:
            with self.subTest(language=lang), override(lang):
                self.client.cookies['django_language'] = lang
                response = self.client.get('/learn/')
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, label)
                self.assertContains(response, 'class="nav-link ', count=3)
                self.assertContains(response, 'href="/learn/" class="nav-link active"')
                self.assertContains(response, 'aria-current="true"', count=1)
                for href in ['/course/', '/reading/', '/dictionary/', '/search/']:
                    self.assertContains(response, f'href="{href}"', count=1)
                self.assertIn('no-store', response['Cache-Control'])

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    @patch('polskiflow.auth.authenticate_access_token', return_value=SupabaseUser('fixture', 'fixture@example.test'))
    def test_language_picker_links_to_polish_and_spanish_without_switching_interface(self, auth):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        picker = reverse('study-languages')
        lesson = reverse('spanish-cafe-pilot')
        course = reverse('course')
        for lang, title, first, second in [
            ('ru', 'Языки', 'Польский', 'Испанский'),
            ('pl', 'Języki', 'Polski', 'Hiszpański'),
            ('en', 'Languages', 'Polish', 'Spanish'),
        ]:
            with self.subTest(language=lang):
                self.client.cookies['django_language'] = lang
                hub = self.client.get(reverse('learn-hub'))
                self.assertNotContains(hub, f'href="{picker}"')
                self.assertNotContains(hub, f'href="{lesson}"')
                response = self.client.get(picker)
                self.assertContains(response, f'<h1>{title}</h1>', html=True)
                self.assertContains(response, f'<h2>{first}</h2>', html=True)
                self.assertContains(response, f'<h2>{second}</h2>', html=True)
                self.assertContains(response, f'href="{course}"', count=1)
                self.assertContains(response, f'href="{lesson}"', count=1)
                self.assertContains(response, 'href="/learn/" class="nav-link active"')
                self.assertEqual(response.headers['Content-Language'], lang)
                self.assertNotIn('django_language', response.cookies)
        self.assertContains(self.client.get(lesson), 'Hola, ¿qué te pongo?')
        self.assertEqual(self.client.get(course).status_code, 200)

    @override_settings(SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=False, SPANISH_CAFE_PILOT_ENABLED=True)
    @patch('polskiflow.auth.authenticate_access_token', return_value=SupabaseUser('fixture', 'fixture@example.test'))
    def test_closed_preview_leaves_only_polish_in_language_picker(self, auth):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        response = self.client.get(reverse('study-languages'))
        self.assertContains(response, f'href="{reverse("course")}"', count=1)
        self.assertNotContains(response, f'href="{reverse("spanish-cafe-pilot")}"')

    @override_settings(STUDY_LANGUAGE_SWITCH_ENABLED=True, SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True)
    @patch('polskiflow.auth.authenticate_access_token')
    def test_compact_menu_matches_both_courses_and_learning_links_keep_their_own_sections(self, auth):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        picker = reverse('study-languages')
        switcher = reverse('study-language-preferences')
        for code, destination in [('pl', 'course'), ('es', 'spanish-cafe-pilot')]:
            with self.subTest(study_language=code):
                auth.return_value = SupabaseUser('fixture', 'fixture@example.test', code)
                response = self.client.get(reverse('learn-hub'))
                self.assertNotContains(response, f'href="{picker}"')
                self.assertNotContains(response, f'href="{switcher}"')
                menu = response.content.decode().split('class="user-menu-popover">', 1)[1].split('</details>', 1)[0]
                self.assertEqual(menu.count('class="user-menu-link"'), 4)
                for name in ("profile", "system-settings", "account-security"):
                    self.assertIn(f'href="{reverse(name)}"', menu)
                self.assertIn(f'href="{reverse("help-center")}?from=', menu)
                self.assertIn(f'action="{reverse("logout")}"', menu)
                for name in ("learning-history", "learning-space"):
                    self.assertNotIn(f'href="{reverse(name)}"', menu)
                profile = self.client.get(reverse("profile"))
                self.assertContains(profile, f'class="task-card study-row study-course-setting" href="{switcher}"', count=1)
                self.assertContains(profile, f'href="{switcher}"', count=1)
                if code == "pl":
                    self.assertContains(profile, f'href="{reverse("learning-history")}"', count=1)
                    self.assertContains(response, f'href="{reverse("learning-space")}"', count=1)
                self.assertContains(response, f'href="{reverse(destination)}"', count=1)
        self.assertRedirects(self.client.get(picker), switcher)

    def test_materials_and_training_keep_correct_section(self):
        for route in ['course', 'lesson', 'reader', 'dictionary', 'news-library', 'global-search', 'study-languages', 'spanish-cafe-pilot']:
            self.assertEqual(navigation_section(route), 'learn')
        for route in ['b1-exam-prep', 'b1-training-run', 'b1-exam-writing', 'dictionary-practice', 'writing-practice']:
            self.assertEqual(navigation_section(route), 'practice')
        self.assertEqual(navigation_section('home'), 'today')
        self.assertEqual(navigation_section('system-settings'), '')
        self.assertEqual(navigation_section(None), '')
