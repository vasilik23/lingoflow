from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_listening_gap import EXERCISES as GAPS
from polskiflow.spanish_phrase_builder import EXERCISES as BUILDERS
from polskiflow.spanish_roleplay import SCENARIOS


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishRoleplayTests(TestCase):
    def setUp(self):
        session = patch(
            "polskiflow.auth.authenticate_access_token",
            return_value=SupabaseUser("eb3a9699-6dee-4820-9071-1417c2d5a659", "learner@example.test", "es"),
        )
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def test_roleplays_have_two_turns_with_distinct_observable_consequences(self):
        self.assertFalse(set(SCENARIOS).intersection(set(GAPS) | set(BUILDERS)))
        for lesson_id, scenario in SCENARIOS.items():
            with self.subTest(lesson_id=lesson_id):
                nodes = scenario["nodes"]
                reached = {"start"}
                outcomes = set()
                for first in nodes["start"]["choices"]:
                    middle = nodes[first["target"]]
                    reached.add(first["target"])
                    self.assertGreaterEqual(len(middle["choices"]), 2)
                    for second in middle["choices"]:
                        end = nodes[second["target"]]
                        reached.add(second["target"])
                        self.assertFalse(end["choices"])
                        outcomes.add(end["result"])
                self.assertEqual(reached, set(nodes))
                self.assertEqual(outcomes, {"success", "miss"})
                self.assertEqual(len({n["line"] for n in nodes.values()}), len(nodes))

    def test_roleplay_is_optional_localized_and_only_rendered_at_writing(self):
        for lesson_id in SCENARIOS:
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                url = reverse(lesson.route)
                self.assertNotContains(self.client.get(url), "data-spanish-roleplay")
                self.assertRedirects(
                    self.client.post(url, {"action": "start", "answer": lesson.correct_answers[0]}),
                    f"{url}?phase=write",
                )
                for locale, title in (("ru", "Разыграй диалог"), ("pl", "Odegraj dialog"), ("en", "Role-play the dialogue")):
                    with self.subTest(locale=locale):
                        self.client.cookies["django_language"] = locale
                        page = self.client.get(f"{url}?phase=write")
                        self.assertContains(page, f'id="study-roleplay-title">{title}</h2>')
                        self.assertContains(page, 'type="application/json"')
                        self.assertContains(page, 'href="#cafe-draft"')
                        self.assertNotContains(page, "data-phrase-builder")
                        self.assertNotContains(page, "data-listening-gap")
                self.assertRedirects(self.client.post(f"{url}?phase=write", {"action": "finish"}), f"{url}?phase=done")
                self.assertNotContains(self.client.get(f"{url}?phase=done"), "data-spanish-roleplay")
