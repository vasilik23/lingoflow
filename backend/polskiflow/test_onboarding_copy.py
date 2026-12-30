"""Public course entry copy without creating learner accounts."""

from django.test import TestCase, override_settings
from django.urls import reverse


class OnboardingCopyTests(TestCase):
    @override_settings(
        STUDY_ACCOUNT_SYNC_ENABLED=True,
        STUDY_LANGUAGE_SWITCH_ENABLED=True,
        SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
        ITALIAN_PILOT_OPEN_TO_LEARNERS=True,
    )
    def test_italian_signup_picker_has_one_level_label_in_each_locale(self):
        start = reverse("study-language-preferences") + "?start=italian"
        for locale, title in (
            ("ru", "Итальянский · A1–B2"),
            ("pl", "Włoski · A1–B2"),
            ("en", "Italian · A1–B2"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                form = self.client.get(reverse("register"), {"next": start})
                self.assertContains(form, f'<option value="it-pilot" selected>{title}</option>')
