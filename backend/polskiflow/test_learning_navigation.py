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
    def test_learn_opens_course_and_all_four_sections_have_peer_navigation(self, auth):
        self.client.cookies[ACCESS_COOKIE] = 'fixture'
        destinations = ['/course/', '/reading/', '/dictionary/', '/my-learning/']
        for lang, label in [('ru', 'Учиться'), ('pl', 'Nauka'), ('en', 'Learn')]:
            with self.subTest(language=lang), override(lang):
                self.client.cookies['django_language'] = lang
                entry = self.client.get('/learn/')
                self.assertRedirects(entry, '/course/', fetch_redirect_response=False)
                self.assertIn('no-store', entry['Cache-Control'])
                for path in destinations:
                    with self.subTest(path=path):
                        response = self.client.get(path)
                        self.assertContains(response, 'class="nav-link ', count=5)
                        expected_nav = 'href="/practice/words/" class="nav-link active"' if path == '/dictionary/' else 'href="/learn/" class="nav-link active"'
                        self.assertContains(response, expected_nav)
                        self.assertContains(response, 'class="nav-link active" aria-current="page"', count=1)
                        self.assertNotContains(response, 'class="back-button" href="/learn/"')
                        html = response.content.decode()
                        if path == '/course/':
                            self.assertIn('class="course-mode-tabs"', html)
                            for href in ('/course/', '/course/skills/', '/saved/'):
                                self.assertIn(f'href="{href}"', html)
                        elif path == '/dictionary/':
                            self.assertIn('words-mode-tabs', html)
                            for href in ('/practice/words/', '/dictionary/'):
                                self.assertIn(f'href="{href}"', html)
                        elif path == '/reading/':
                            self.assertIn('class="back-button"', html)
                        else:
                            tabs = html.split('<nav class="learning-section-nav"', 1)[1].split('</nav>', 1)[0]
                            self.assertEqual(tabs.count('aria-current="page"'), 1)
                            self.assertIn('data-course-learn-tabs="pl"', tabs)
                            self.assertIn('data-tab-layout="wrap"', tabs)
                            if lang == "pl":
                                self.assertIn("<span>Czytanie</span>", tabs)
                            self.assertIn(f'href="{path}" aria-current="page"', tabs)
                            for href in destinations:
                                self.assertIn(f'href="{href}"', tabs)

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
                hub = self.client.get(reverse('learn-hub'), follow=True)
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
                response = self.client.get(reverse('learn-hub'), follow=True)
                self.assertContains(response, f'href="{picker}"')
                self.assertContains(response, 'class="toolbar-course-pill"')
                self.assertNotContains(response, 'class="toolbar-course-chip"')
                menu = response.content.decode().split('class="user-menu-popover">', 1)[1].split('</details>', 1)[0]
                sections = ["profile", "system-settings", "privacy"]
                self.assertEqual(menu.count('class="user-menu-link"'), len(sections))
                indexes = [menu.index(f'href="{reverse(name)}"') for name in sections]
                self.assertEqual(indexes, sorted(indexes))
                core, utilities = menu.split('class="user-menu-utilities">', 1)
                self.assertNotIn(f'href="{reverse("help-center")}', core)
                self.assertIn(f'href="{reverse("help-center")}?from=', utilities)
                self.assertIn(f'action="{reverse("logout")}"', utilities)
                self.assertNotIn(f'href="{reverse("learning-space")}"', menu)
                profile = self.client.get(reverse("profile"))
                self.assertNotContains(profile, 'class="toolbar-course-chip"')
                settings = self.client.get(reverse("system-settings"))
                self.assertContains(settings, f'study-course-setting" href="{switcher}"', count=1)
                self.assertContains(profile, f'href="{reverse("learning-history")}"', count=1)
                if code == "pl":
                    self.assertContains(response, f'href="{reverse("saved-learning")}"', count=1)
                    self.assertEqual(response.redirect_chain, [(reverse(destination), 302)])
                else:
                    self.assertEqual(response.redirect_chain, [])
                    lesson_url = reverse(destination)
                    content = response.content.decode()
                    recommendation, catalogue = content.split('<section class="spanish-learn-catalog"', 1)
                    self.assertIn(f'href="{lesson_url}" aria-describedby="spanish-learn-next-title" data-spanish-learn-next', recommendation)
                    self.assertEqual(catalogue.count(f'href="{lesson_url}"'), 1)
                    self.assertNotIn(f'href="{lesson_url}"', menu)
                    self.assertNotContains(response, 'class="learning-section-nav"')
        self.assertRedirects(self.client.get(picker), switcher)

    def test_materials_and_training_keep_correct_section(self):
        for route in ['course', 'lesson', 'reader', 'news-library', 'global-search', 'study-languages', 'spanish-cafe-pilot']:
            self.assertEqual(navigation_section(route), 'learn')
        for route in ['dictionary', 'dictionary-practice', 'word-decks']:
            self.assertEqual(navigation_section(route), 'words')
        for route in ['b1-exam-prep', 'b1-training-run', 'b1-exam-writing', 'writing-practice']:
            self.assertEqual(navigation_section(route), 'practice')
        self.assertEqual(navigation_section('learning-history'), 'progress')
        self.assertEqual(navigation_section('home'), 'today')
        self.assertEqual(navigation_section('system-settings'), '')
        self.assertEqual(navigation_section(None), '')
