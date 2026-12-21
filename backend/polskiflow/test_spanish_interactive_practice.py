from datetime import date
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseUser
from polskiflow.spanish_lessons import BY_ID
from polskiflow.spanish_pilot import PROGRESS_COOKIE
from polskiflow.study_review_store import StudyRow

EXERCISES = {
    "cafe": "data-phrase-builder", "a1-pharmacy": "data-phrase-builder", "a1-numbers-prices": "data-phrase-builder",
    "a1-family": "data-listening-gap", "a1-weather-plans": "data-listening-gap",
    "a1-restaurant": "data-spanish-roleplay", "a1-hotel": "data-spanish-roleplay", "a1-taxi-airport": "data-spanish-roleplay",
    "a2-exchange-size": "data-phrase-builder",
    "a2-train-cancelled": "data-phrase-builder", "introductions": "data-listening-gap",
    "a2-weekend-plans": "data-listening-gap", "a2-hotel-luggage": "data-listening-gap",
    "directions": "data-spanish-roleplay", "a2-order-mixup": "data-spanish-roleplay",
    "shopping": "data-spanish-roleplay", "time-transport": "data-phrase-builder",
    "a2-reschedule": "data-spanish-roleplay", "a2-yesterday": "data-listening-gap",
    "a2-pharmacy": "data-spanish-roleplay", "a2-doctor-appointment": "data-spanish-roleplay",
    "a2-apartment-repair": "data-phrase-builder", "a2-restaurant-allergy": "data-listening-gap",
    "b1-job-interview": "data-spanish-roleplay", "b1-service-complaint": "data-phrase-builder",
    "b1-remote-work-debate": "data-listening-gap",
    "b1-rental-contract": "data-spanish-roleplay",
    "b1-project-deadline": "data-phrase-builder",
    "b1-travel-insurance": "data-listening-gap",
    "b1-bank-mortgage": "data-listening-gap",
    "b1-doctor-specialist": "data-phrase-builder",
    "b1-car-rental": "data-listening-gap",
    "b1-volunteer-community": "data-phrase-builder",
    "b2-budget-negotiation": "data-spanish-roleplay",
    "b2-policy-proposal": "data-phrase-builder",
    "b2-media-factcheck": "data-listening-gap",
    "b2-team-conflict": "data-spanish-roleplay",
    "b2-customer-escalation": "data-phrase-builder",
    "b2-sustainability-report": "data-listening-gap",
    "b2-ai-ethics": "data-listening-gap",
    "b2-urban-mobility": "data-phrase-builder",
    "b2-consumer-rights": "data-listening-gap",
    "b2-career-feedback": "data-phrase-builder",
}


@override_settings(
    STUDY_LANGUAGE_SWITCH_ENABLED=True,
    SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True,
    STUDY_ACCOUNT_SYNC_ENABLED=False,
)
class SpanishInteractivePracticeTests(TestCase):
    def setUp(self):
        session = patch(
            "polskiflow.auth.authenticate_access_token",
            side_effect=lambda token: SupabaseUser("eb3a9699-6dee-4820-9071-1417c2d5a659", "learner@example.test", token),
        )
        session.start()
        self.addCleanup(session.stop)
        self.client.cookies[ACCESS_COOKIE] = "es"

    def test_practice_lists_one_exercise_per_lesson_without_prerequisites(self):
        self.assertEqual(set(EXERCISES), set(BY_ID))
        practice = self.client.get(reverse("practice-hub"))
        self.assertContains(practice, "Интерактивные упражнения")
        self.assertContains(practice, 'class="card study-interactive-group"', count=3)
        self.assertNotContains(practice, 'class="practice-level-selector"')
        self.assertContains(practice, 'class="practice-group-direction"', count=3)
        for lesson_id, marker in EXERCISES.items():
            with self.subTest(lesson_id=lesson_id):
                url = reverse("spanish-interactive-practice", args=[lesson_id])
                quick = practice.context["interactive"]["quick_start"]["url"]
                self.assertContains(practice, f'href="{url}"', count=1 + int(quick == url))
                page = self.client.get(url)
                self.assertContains(page, marker)
                self.assertContains(page, 'class="practice-screen-header"', count=1)
                self.assertContains(page, 'id="study-exercise-title"', count=1)
                group = {"data-phrase-builder": "phrase_builder", "data-listening-gap": "listening_gap",
                         "data-spanish-roleplay": "roleplay"}[marker]
                self.assertContains(page, f'href="/practice/?interactive={group}#spanish-interactive"')
                reopened = self.client.get(f"/practice/?interactive={group}")
                self.assertContains(reopened, 'class="card study-interactive-group" open', count=1)
                self.assertContains(page, 'href="/practice/" class="nav-link active"')
                self.assertNotContains(page, 'id="cafe-draft"')
                self.assertFalse(any(key.startswith(PROGRESS_COOKIE) for key in page.cookies))
                self.assertIn("no-store", page.headers["Cache-Control"])

    def test_drill_header_names_the_situation_without_repeating_the_format_heading(self):
        for lesson_id, old_heading in (
            ("cafe", "study-phrase-title"),
            ("introductions", "study-gap-title"),
            ("directions", "study-roleplay-title"),
        ):
            with self.subTest(lesson_id=lesson_id):
                response = self.client.get(reverse("spanish-interactive-practice", args=[lesson_id]))
                title = response.context["labels"]["title"]
                self.assertContains(response, f'<h1 id="study-exercise-title">{title}</h1>', html=True)
                self.assertNotContains(response, f'id="{old_heading}"')
                self.assertContains(response, f'{response.context["exercise_title"]} · A1')
                self.assertContains(response, "spanish-drill.css")
                self.assertContains(response, "<noscript>")

    def test_level_filter_shows_only_matching_exercises_and_all_restores_full_catalog(self):
        path = reverse("practice-hub")
        for locale, level_label in (("ru", "Уровень:"), ("pl", "Poziom:"), ("en", "Level:")):
            self.client.cookies["django_language"] = locale
            for level in ("A1", "A2", "B1"):
                with self.subTest(locale=locale, level=level):
                    page = self.client.get(path, {"interactive_level": level})
                    self.assertContains(page, f"{level_label} {level}")
                    self.assertNotContains(page, "practice-level-selector")
                    for lesson_id, lesson in BY_ID.items():
                        url = reverse("spanish-interactive-practice", args=[lesson_id])
                        self.assertContains(page, url, count=int(lesson.level == level) + int(page.context["interactive"]["quick_start"]["lesson_id"] == lesson_id))
                    self.assertNotContains(page, 'class="card study-interactive-group" open')
            all_levels = self.client.get(path, {"interactive_level": "B9", "interactive": "unknown"})
            self.assertEqual(all_levels.context["interactive"]["selected_level"], "")
            self.assertContains(all_levels, 'href="/practice/es/interactive/', count=len(BY_ID) + 1)
            self.assertNotContains(all_levels, 'class="card study-interactive-group" open')
            self.assertNotContains(all_levels, 'interactive_level=B9')

    def test_quick_start_skips_completed_exercises_and_keeps_level_filter(self):
        path = reverse("practice-hub")
        page = self.client.get(path)
        quick = page.context["interactive"]["quick_start"]
        self.assertEqual(quick["lesson_id"], "cafe")
        self.assertContains(page, f'href="{quick["url"]}" data-study-quick-exercise')
        self.assertNotContains(page, 'id="practice-review-note-title"')
        self.assertContains(self.client.get(path, {"view": "reviews"}), 'id="practice-review-note-title"')
        self.client.post(reverse("spanish-interactive-complete", args=["cafe", "phrase_builder"]))
        page = self.client.get(path)
        self.assertNotEqual(page.context["interactive"]["quick_start"]["lesson_id"], "cafe")
        a2 = self.client.get(path, {"interactive_level": "A2"}).context["interactive"]["quick_start"]
        self.assertEqual(a2["level"], "A2")
        self.assertIn("interactive_level=A2", a2["url"])
        catalog = page.context["interactive"]
        for group in catalog["groups"]:
            for exercise in group["exercises"]:
                if not exercise["completed"]:
                    self.client.post(reverse("spanish-interactive-complete", args=[exercise["lesson_id"], exercise["kind"]]))
        done = self.client.get(path)
        self.assertEqual(done.context["interactive"]["completed_count"], len(BY_ID))
        self.assertNotContains(done, "data-study-quick-exercise")

    def test_exercise_return_preserves_level_and_reopens_only_its_group(self):
        path = reverse("practice-hub")
        route = reverse("spanish-interactive-practice", args=["a2-yesterday"])
        page = self.client.get(path, {"interactive_level": "A2"})
        self.assertContains(page, f'href="{route}?interactive_level=A2"')
        exercise = self.client.get(route, {"interactive_level": "A2"})
        back = f"{path}?interactive=listening_gap&interactive_level=A2"
        self.assertContains(exercise, f'{back.replace("&", "&amp;")}#spanish-interactive')
        filtered = self.client.get(back)
        self.assertEqual(filtered.context["interactive"]["selected_level"], "A2")
        self.assertContains(filtered, 'class="card study-interactive-group" open', count=1)
        self.assertNotContains(filtered, "/practice/es/interactive/introductions/")
        self.assertNotContains(self.client.get(route, {"interactive_level": "A1"}), "interactive_level=A1")

    def test_next_follows_catalogue_order_within_group_and_level_without_wraparound(self):
        for level in ("", "A1", "A2"):
            with self.subTest(level=level):
                catalogue = self.client.get(reverse("practice-hub"), {"interactive_level": level})
                self.assertEqual(len(catalogue.context["interactive"]["groups"]), 3)
                for group in catalogue.context["interactive"]["groups"]:
                    entries = group["exercises"]
                    for index, entry in enumerate(entries):
                        page = self.client.get(entry["url"])
                        self.assertContains(page, f'Задание {index + 1} из {len(entries)} в этой группе')
                        self.assertFalse(any(key.startswith(PROGRESS_COOKIE) for key in page.cookies))
                        if index + 1 < len(entries):
                            target = entries[index + 1]
                            self.assertContains(page, f'href="{target["url"]}" aria-describedby="exercise-next-preview"')
                            self.assertContains(page, target["title"])
                        else:
                            self.assertNotContains(page, 'aria-describedby="exercise-next-preview"')
                            self.assertContains(page, 'class="compact-button" href="/practice/?interactive=')

    def test_next_caption_and_position_are_localized(self):
        route = reverse("spanish-interactive-practice", args=["cafe"])
        for locale, caption, position in (
            ("pl", "Następne ćwiczenie", "Ćwiczenie 1 z 15 w tej grupie"),
            ("en", "Next exercise", "Exercise 1 of 15 in this group"),
        ):
            with self.subTest(locale=locale):
                self.client.cookies["django_language"] = locale
                page = self.client.get(route)
                self.assertContains(page, caption)
                self.assertContains(page, position)

    def test_learn_lists_a_separate_practice_shortcut_for_every_spanish_lesson(self):
        levels = {lesson.level for lesson in BY_ID.values()}
        pages = {level: self.client.get(reverse("learn-hub"), {"level": level}) for level in levels}
        for level, learn in pages.items():
            self.assertContains(learn, "study-lesson-practice", count=sum(item.level == level for item in BY_ID.values()))
        for lesson_id, lesson in BY_ID.items():
            with self.subTest(lesson_id=lesson_id):
                learn = pages[lesson.level]
                title_id = f"study-lesson-{lesson_id}"
                route = reverse("spanish-interactive-practice", args=[lesson_id])
                self.assertContains(learn, f'id="{title_id}"')
                self.assertContains(learn, f'href="{reverse(lesson.route)}"')
                self.assertContains(learn, f'href="{route}?interactive_level={lesson.level}&amp;from=learn" aria-describedby="{title_id}"')
        self.assertNotContains(self.client.get(reverse("home")), "study-lesson-practice")
        self.client.cookies[ACCESS_COOKIE] = "pl"
        self.assertNotContains(self.client.get(reverse("learn-hub"), follow=True), "study-lesson-practice")

    def test_learn_shortcut_and_next_return_to_the_same_level_in_learn(self):
        lesson = BY_ID["cafe"]
        origin = reverse(lesson.route)
        self.client.post(origin, {"action": "start", "answer": lesson.correct_answers[0]})
        study_cookie = next(key for key in self.client.cookies if key.startswith(PROGRESS_COOKIE))
        before = self.client.cookies[study_cookie].value
        route = reverse("spanish-interactive-practice", args=[lesson.id])
        page = self.client.get(route, {"from": "learn"})
        self.assertContains(page, 'href="/learn/?level=A1#study-level-A1"')
        self.assertContains(page, "К списку уроков")
        self.assertContains(page, 'href="/learn/" class="nav-link active"')
        next_url = reverse("spanish-interactive-practice", args=["time-transport"])
        self.assertContains(page, f'{next_url}?interactive_level=A1&amp;from=learn')
        self.assertContains(self.client.get(next_url, {"interactive_level": "A1", "from": "learn"}), 'href="/learn/?level=A1#study-level-A1"')
        self.assertEqual(self.client.cookies[study_cookie].value, before)
        self.assertContains(self.client.get(reverse("learn-hub")), f'href="{origin}?phase=write"')
        self.assertContains(self.client.get(route, {"from": "invalid"}), 'href="/practice/?interactive=phrase_builder#spanish-interactive"')

    def test_full_lesson_link_resumes_existing_step_but_does_not_change_progress(self):
        for lesson_id in ("cafe", "a2-yesterday"):
            with self.subTest(lesson_id=lesson_id):
                lesson = BY_ID[lesson_id]
                route = reverse(lesson.route)
                exercise_route = reverse("spanish-interactive-practice", args=[lesson_id])
                resume_url = route + "?resume=1"
                for source in ({}, {"from": "learn"}):
                    page = self.client.get(exercise_route, source)
                    self.assertContains(page, f'href="{resume_url}"')
                    self.assertContains(page, "Открыть полный урок")
                self.assertRedirects(self.client.get(resume_url), route)
                self.client.post(route, {"action": "start", "answer": lesson.correct_answers[0]})
                key = next(k for k in self.client.cookies if k.startswith(PROGRESS_COOKIE))
                before = self.client.cookies[key].value
                self.assertRedirects(self.client.get(resume_url), route + "?phase=write")
                self.assertEqual(self.client.cookies[key].value, before)
                self.client.post(route + "?phase=write", {"action": "finish"})
                self.assertRedirects(self.client.get(resume_url), route)

    def test_opening_an_exercise_keeps_started_lesson_and_rejects_posts(self):
        lesson = BY_ID["a2-order-mixup"]
        start = reverse(lesson.route)
        self.client.post(start, {"action": "start", "answer": lesson.correct_answers[0]})
        cookie_key = next(key for key in self.client.cookies if key.startswith(PROGRESS_COOKIE))
        cookie = self.client.cookies[cookie_key].value
        route = reverse("spanish-interactive-practice", args=[lesson.id])
        self.assertEqual(self.client.get(route).status_code, 200)
        self.assertEqual(self.client.post(route, {"action": "finish"}).status_code, 405)
        self.assertEqual(self.client.cookies[cookie_key].value, cookie)
        self.assertContains(self.client.get(start + "?phase=write"), 'id="cafe-draft"')

    @override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, SUPABASE_URL="https://project.invalid",
                       SUPABASE_ANON_KEY="test-key")
    def test_explicit_review_tab_and_standalone_does_not_read_account_progress(self):
        with patch("polskiflow.study_review_store.load_study_rows", return_value={
            "cafe": StudyRow("cafe", completed_on=date(2026, 12, 1), due_on=date(2026, 12, 2)),
        }) as load:
            practice = self.client.get(reverse("practice-hub"), {"view": "reviews"})
            self.assertContains(practice, 'id="study-due-title"')
            self.assertContains(practice, 'href="/practice/?view=reviews&amp;remember_tab=1" aria-current="page"')
            self.assertNotContains(practice, 'id="spanish-interactive"')
            exercise_tab = self.client.get(reverse("practice-hub"), {"view": "exercises", "interactive_level": "B1"})
            self.assertContains(exercise_tab, 'id="spanish-interactive"')
            self.assertContains(exercise_tab, 'href="/practice/?view=reviews&amp;remember_tab=1&amp;interactive_level=B1"')
            self.assertNotContains(exercise_tab, 'id="study-due-title"')
            self.assertTrue(all(exercise["level"] == "B1" for group in exercise_tab.context["interactive"]["groups"]
                                for exercise in group["exercises"]))
            load.reset_mock()
            self.assertEqual(self.client.get(reverse("spanish-interactive-practice", args=["cafe"])).status_code, 200)
            load.assert_not_called()

    def test_spanish_only_access_and_localized_navigation(self):
        route = reverse("spanish-interactive-practice", args=["cafe"])
        self.assertRedirects(Client().get(route), "/login/?next=%2Fpractice%2Fes%2Finteractive%2Fcafe%2F",
                             fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("spanish-interactive-practice", args=["nonexistent-lesson"])).status_code, 404)
        for locale, headline in (("pl", "Ćwiczenia interaktywne"), ("en", "Interactive exercises")):
            self.client.cookies["django_language"] = locale
            self.assertContains(self.client.get(reverse("practice-hub")), headline)
        self.client.cookies[ACCESS_COOKIE] = "pl"
        self.assertRedirects(self.client.get(route), reverse("practice-hub"), fetch_redirect_response=False)
        self.assertNotContains(self.client.get(reverse("practice-hub")), 'id="spanish-interactive"')
