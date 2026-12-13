from datetime import date
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.staticfiles import finders
from django.test import Client, TestCase, override_settings
from django.templatetags.static import static
from django.urls import reverse

from polskiflow.auth import ACCESS_COOKIE, SupabaseSession, SupabaseUser
from polskiflow.italian_pilot import italian_pilot_course
from polskiflow.italian_topic_categories import italian_topic_categories
from polskiflow.package_courses import registered_package
from polskiflow.progress_store import DashboardProgress
from polskiflow.study_review_store import StudyRow

_OWNER = "10000000-0000-4000-8000-000000000001"
_OTHER = "20000000-0000-4000-8000-000000000002"


@override_settings(STUDY_ACCOUNT_SYNC_ENABLED=True, STUDY_LANGUAGE_SWITCH_ENABLED=True,
                   SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OWNER_ID=_OWNER,
                   ITALIAN_PILOT_OPEN_TO_LEARNERS=False,
                   SUPABASE_URL="https://example.supabase.co", SUPABASE_ANON_KEY="test-fixture")
class ItalianPilotTests(TestCase):
    def setUp(self):
        super().setUp()
        self.owner = SupabaseUser(_OWNER, "owner@example.test", study_language="es")
        self.other = SupabaseUser(_OTHER, "other@example.test", study_language="es")
        self.token_users = {"owner": self.owner, "other": self.other}
        self.rows = {}
        self.reject_save = False
        self.saved = []
        self._mock("polskiflow.auth.authenticate_access_token", side_effect=self.token_users.get)
        self._mock("polskiflow.package_course_views.load_study_rows", side_effect=self.load)
        self._mock("polskiflow.package_course_views.finish_study_lesson", side_effect=self.finish)
        self._mock("polskiflow.package_course_views._mutation_rate_limit", return_value=None)

    def _mock(self, name, **kwargs):
        p = patch(name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def load(self, token, owner, course):
        self.assertEqual((token, owner, course), ("owner", _OWNER, "it-pilot"))
        return dict(self.rows)

    def finish(self, token, owner, course, lesson, day):
        self.assertEqual((token, owner, course), ("owner", _OWNER, "it-pilot"))
        self.saved.append(lesson)
        if self.reject_save:
            return None
        return self.rows.setdefault(lesson, StudyRow(lesson_id=lesson, completed_on=day))

    def browser(self, token):
        browser = Client(enforce_csrf_checks=True)
        browser.cookies[ACCESS_COOKIE] = token
        browser.cookies["django_language"] = "ru"
        return browser

    def test_italian_public_entry_is_off_for_an_owner_only_pilot(self):
        self.assertNotContains(self.client.get(reverse("home")), "/demo/it/")
        self.assertNotContains(self.client.get(reverse("register")), 'value="it-pilot"')
        self.assertEqual(self.client.get(reverse("italian-guest-demo")).status_code, 404)

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True)
    def test_guest_registration_and_first_italian_completion(self):
        guest = Client(enforce_csrf_checks=True)
        guest.cookies["django_language"] = "ru"
        demo = reverse("italian-guest-demo")
        first = reverse("italian-pilot-activity", args=["cafe"])
        second = reverse("italian-pilot-activity", args=["reading-menu"])
        start = reverse("study-language-preferences") + "?start=italian"
        signup = reverse("register")
        self.assertContains(guest.get(reverse("home")), f'href="{demo}"')
        self.assertContains(guest.get(demo), "Un caffè, per favore.")
        token = {"csrfmiddlewaretoken": guest.cookies["csrftoken"].value}
        self.assertContains(guest.post(demo, {**token, "answer": "thanks"}), "Не совсем")
        self.assertContains(guest.post(demo, {**token, "answer": "coffee"}), "Верно!")
        self.assertEqual(self.rows, {})
        self.assertContains(guest.get(signup, {"next": start}), 'value="it-pilot" selected')
        with patch("polskiflow.auth_views.sign_up", return_value=SupabaseSession("owner", "fixture", 3600, self.owner)) as create:
            reply = guest.post(signup, {**token, "next": start, "study_language": "it-pilot",
                                       "email": "new-learner@example.test", "password": "SamplePassword875"})
        self.assertEqual(create.call_args.kwargs["study_language"], "pl")
        self.assertRedirects(reply, reverse("home"), fetch_redirect_response=False)
        self.assertIn("web_italian_pilot", reply.cookies)
        self.assertContains(guest.get(reverse("home")), f'data-study-today-primary href="{first}"')
        guest.get(first)
        completion = guest.post(first, {"csrfmiddlewaretoken": guest.cookies["csrftoken"].value, "selected_index": 0})
        self.assertContains(completion, f'data-next-course-lesson href="{second}"')
        self.assertIn("cafe", self.rows)
        self.assertContains(guest.get(reverse("home")), f'data-study-today-primary href="{second}"')
        self.assertContains(guest.get(reverse("learning-history")), "Готово: 1 / 134")

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True)
    def test_confirmation_keeps_italian_intent_without_sending_real_mail(self):
        start = reverse("study-language-preferences") + "?start=italian"
        login = reverse("login")
        with patch("polskiflow.auth_views.sign_up", return_value=None) as create:
            result = self.client.post(reverse("register"), {
                "study_language": "it-pilot", "email": "new-learner@example.test",
                "password": "SamplePassword875", "next": start,
            })
        callback = urlsplit(create.call_args.kwargs["email_redirect_to"])
        self.assertEqual(callback.path, login)
        self.assertEqual(parse_qs(callback.query)["next"], [start])
        self.assertNotIn("web_italian_pilot", result.cookies)
        with patch("polskiflow.auth_views.sign_in", return_value=SupabaseSession("owner", "fixture", 3600, self.owner)):
            result = self.client.post(login, {"email": "new-learner@example.test",
                                              "password": "SamplePassword875", "next": start})
        self.assertRedirects(result, start, fetch_redirect_response=False)
        self.assertNotIn("web_italian_pilot", result.cookies)
        self.assertContains(self.client.get(start), 'value="it-pilot" selected')
        selected = self.client.post(start, {"study_language": "it-pilot"})
        self.assertIn("web_italian_pilot", selected.cookies)
        self.assertRedirects(selected, reverse("home"), fetch_redirect_response=False)

    def test_clothes_shop_roundtrip_uses_existing_formats_and_progress(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        keys = ("clothes-reading", "clothes-listening", "clothes-try-on",
                "clothes-size-request", "clothes-size-dialogue")
        reading, listen, phrase, writing, dialogue = [reverse("italian-pilot-activity", args=[k]) for k in keys]
        learn = owner.get(reverse("learn-hub"))
        self.assertContains(learn, "В магазине одежды")
        self.assertContains(learn, f'href="{reading}"')
        library = owner.get(reverse("italian-pilot-reading"))
        self.assertContains(library, reading + "?origin=library")
        self.assertNotContains(library, dialogue)
        practice = owner.get(reverse("practice-hub"), {"topic": "clothes-shop"})
        for url in (listen, phrase, dialogue):
            self.assertContains(practice, url + "?practice_topic=clothes-shop")
        page = owner.get(listen)
        for speed in ("normal", "slow"):
            asset = f"polskiflow/audio/italian/a1/clothes-shop-{speed}.mp3"
            self.assertTrue(finders.find(asset))
            self.assertContains(page, f'src="{static(asset)}"')
        self.assertNotContains(page, "maglietta blu")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}

        def submit(url, **data):
            return owner.post(url, {**token, **data})

        self.assertNotContains(submit(reading, answer="S"), "data-next-course-lesson")
        self.assertEqual(self.rows, {})
        for url, data, nxt in (
            (reading, {"answer": "m"}, listen),
            (listen, {"answer": "BLU"}, phrase),
            (phrase, {"token_order": [1, 3, 0, 2]}, writing),
            (writing, {"answer": "Avete una M?"}, dialogue),
        ):
            self.assertContains(submit(url, **data), f'data-next-course-lesson href="{nxt}"')
        self.assertContains(submit(phrase, token_order=[1, 3, 0, 2]), "Сохранить фразу")
        self.assertNotContains(submit(dialogue, dialogue_reply="1"), "data-next-course-lesson")
        self.assertNotIn(keys[-1], self.rows)
        next_turn = submit(dialogue, dialogue_reply="0")
        self.assertContains(next_turn, "La vuole provare?")
        outcome = submit(dialogue, dialogue_path=["0"], dialogue_reply="1")
        self.assertContains(outcome, "Il camerino è in fondo, a destra.")
        self.assertEqual(set(self.rows), set(keys))
        self.assertContains(owner.get(reverse("learning-history")), "Готово: 5 / 134")

    def test_restaurant_roundtrip_uses_existing_formats_and_progress(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        keys = ("restaurant-reading", "restaurant-listening", "restaurant-bill",
                "restaurant-table", "restaurant-dialogue")
        reading, listen, phrase, writing, dialogue = [reverse("italian-pilot-activity", args=[k]) for k in keys]
        learn = owner.get(reverse("learn-hub"))
        self.assertContains(learn, "В ресторане")
        self.assertContains(learn, f'href="{reading}"')
        library = owner.get(reverse("italian-pilot-reading"))
        self.assertContains(library, reading + "?origin=library")
        self.assertNotContains(library, dialogue)
        practice = owner.get(reverse("practice-hub"), {"topic": "restaurant"})
        for url in (listen, phrase, dialogue):
            self.assertContains(practice, url + "?practice_topic=restaurant")
        page = owner.get(listen)
        for speed in ("normal", "slow"):
            asset = f"polskiflow/audio/italian/a1/restaurant-{speed}.mp3"
            self.assertTrue(finders.find(asset))
            self.assertContains(page, f'src="{static(asset)}"')
        self.assertNotContains(page, "bicchiere d’acqua")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}

        def submit(url, **data):
            return owner.post(url, {**token, **data})

        self.assertNotContains(submit(reading, answer="pizza"), "data-next-course-lesson")
        self.assertEqual(self.rows, {})
        for url, data, nxt in (
            (reading, {"answer": "pasta al pomodoro"}, listen),
            (listen, {"answer": "ACQUA"}, phrase),
            (phrase, {"token_order": [2, 1, 3, 0]}, writing),
            (writing, {"answer": "Avete un tavolo per due?"}, dialogue),
        ):
            self.assertContains(submit(url, **data), f'data-next-course-lesson href="{nxt}"')
        self.assertContains(submit(phrase, token_order=[2, 1, 3, 0]), "Сохранить фразу")
        self.assertNotContains(submit(dialogue, dialogue_reply="0"), "data-next-course-lesson")
        self.assertNotIn(keys[-1], self.rows)
        second_wrong = submit(dialogue, dialogue_path=["1"], dialogue_reply="0")
        self.assertContains(second_wrong, "Certo, le porto un caffè.")
        self.assertNotIn(keys[-1], self.rows)
        next_turn = submit(dialogue, dialogue_reply="1")
        self.assertContains(next_turn, "Desidera altro?")
        outcome = submit(dialogue, dialogue_path=["1"], dialogue_reply="1")
        self.assertContains(outcome, "Certo, le porto subito il conto.")
        self.assertEqual(set(self.rows), set(keys))
        self.assertContains(owner.get(reverse("learning-history")), "Готово: 5 / 134")

    def test_new_everyday_topics_can_be_completed_and_reviewed_independently(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        course = owner.get(reverse("learn-hub"))
        library = owner.get(reverse("italian-pilot-reading"))
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        for slug, title, read, listen, order, write, first, second, result in (
            ("pharmacy", "В аптеке", "8 euro", "CEROTTI", [1, 2, 0],
             "Quanto costa questo termometro?", 1, 1, "Costa otto euro."),
            ("post-office", "На почте", "a Bologna", "indirizzo", [1, 2, 0],
             "C’è un codice di tracciamento?", 0, 0, "il numero di tracciamento è sulla ricevuta"),
            ("appointment", "Запись к парикмахеру", "venerdì", "martedì", [2, 1, 0],
             "Va bene martedì alle tre.", 1, 1, "ci vediamo martedì alle tre"),
            ("museum", "В музее", "due biglietti", "SETTE", [2, 1, 3, 0],
             "A che ora chiudete?", 0, 1, "Buona visita!"),
            ("home-repair", "Проблема в квартире", "alle dieci", "luce", [2, 1, 3, 0],
             "Potrebbe venire domani?", 1, 0, "a domani alle dieci!"),
            ("meeting-friends", "Встреча с друзьями", "al parco", "cinema", [1, 3, 0, 2],
             "Ti va una passeggiata?", 0, 0, "Ci vediamo al parco alle cinque."),
            ("city-bus", "На городском автобусе", "12", "FERMATA", [1, 2, 0],
             "A quale fermata devo scendere?", 1, 1, "Scenda in piazza Verdi."),
            ("work-message", "Рабочее сообщение", "15:00", "pranzo", [1, 2, 0],
             "Domani ti invio il file.", 0, 0, "te lo mando entro le quattro."),
            ("supermarket", "В супермаркете", "il latte", "corsia", [2, 1, 0],
             "Una busta, per favore.", 0, 1, "ecco un sacchetto."),
            ("weekend-weather", "Погода и планы на выходные", "domenica mattina", "SOLE", [1, 2, 0],
             "Piove sabato.", 0, 1, "ci vediamo domenica alle dieci!"),
            ("airport", "В аэропорту", "12", "DODICI", [1, 2, 0],
             "Ho soltanto il bagaglio a mano.", 0, 1, "Buon viaggio!"),
            ("italian-class", "На уроке итальянского", "la parola biglietto", "VENTI", [1, 2, 0],
             "Questa parola come si scrive?", 0, 1, "Si scrive con due t: biglietto."),
            ("laundromat", "В прачечной самообслуживания", "3", "30", [1, 2, 0],
             "Quanto dura il ciclo di lavaggio?", 0, 1, "Il programma rapido dura trenta minuti."),
            ("family", "Разговор о семье", "Sara", "19", [1, 2, 0],
             "Ho una sorella e un fratello.", 0, 1, "Diciannove, capito!"),
            ("library", "В библиотеке", "un libro di italiano", "VENERDÌ", [1, 2, 0],
             "Quando devo riportare il libro?", 0, 1, "Può tenere il libro fino a venerdì."),
            ("lost-found", "В бюро находок", "la borsa nera", "NERA", [1, 2, 0],
             "Dove si trova l’ufficio degli oggetti smarriti?", 0, 1, "È al piano terra, accanto all’uscita."),
            ("wifi", "Подключение к Wi-Fi", "in albergo", "OSPITI", [1, 2, 0],
             "Non funziona il WiFi.", 0, 1, "Provi a scegliere la rete Ospiti."),
        ):
            with self.subTest(topic=slug):
                ids = [f"{slug}-{suffix}" for suffix in ("reading", "listening", "phrase", "writing", "dialogue")]
                urls = [reverse("italian-pilot-activity", args=[key]) for key in ids]
                self.assertContains(course, title)
                self.assertContains(library, urls[0] + "?origin=library")
                practice = owner.get(reverse("practice-hub"), {"topic": slug})
                for position in (1, 2, 4):
                    self.assertContains(practice, urls[position] + f"?practice_topic={slug}")
                audio_page = owner.get(urls[1])
                for speed in ("normal", "slow"):
                    asset = f"polskiflow/audio/italian/a1/{slug}-{speed}.mp3"
                    self.assertTrue(finders.find(asset))
                    self.assertContains(audio_page, f'src="{static(asset)}"')
                before = set(self.rows)
                failed = owner.post(urls[0], {**token, "answer": "incorrect"})
                self.assertNotContains(failed, "data-next-course-lesson")
                self.assertEqual(set(self.rows), before)
                for i, data in enumerate((
                    {"answer": read}, {"answer": listen}, {"token_order": order}, {"answer": write},
                )):
                    response = owner.post(urls[i], {**token, **data})
                    self.assertContains(response, f'data-next-course-lesson href="{urls[i + 1]}"')
                    if i == 2:
                        self.assertContains(response, "Сохранить фразу")
                wrong = owner.post(urls[-1], {**token, "dialogue_reply": str(1 - first)})
                self.assertNotContains(wrong, result)
                wrong = owner.post(urls[-1], {
                    **token, "dialogue_path": [str(first)], "dialogue_reply": str(1 - second),
                })
                self.assertNotContains(wrong, result)
                self.assertNotIn(ids[-1], self.rows)
                finished = owner.post(urls[-1], {
                    **token, "dialogue_path": [str(first)], "dialogue_reply": str(second),
                })
                self.assertContains(finished, result)
                self.assertEqual(set(self.rows) - before, set(ids))
        self.assertContains(owner.get(reverse("learning-history")), "Готово: 85 / 134")

    def test_owner_only_and_not_registered_for_native_api(self):
        home = reverse("italian-pilot-home")
        lesson = reverse("italian-pilot-activity", args=["cafe"])
        guest = self.client.get(home)
        self.assertEqual(guest.status_code, 302)
        self.assertIn("/login/", guest["Location"])
        visitor = self.browser("other")
        self.assertEqual(visitor.get(home).status_code, 404)
        self.assertEqual(visitor.get(lesson).status_code, 404)
        self.assertEqual(visitor.get(lesson.replace("cafe", "not-a-lesson")).status_code, 404)
        self.assertIsNone(registered_package("it-pilot"))
        owner = self.browser("owner")
        chooser = owner.get(reverse("study-language-preferences"))
        self.assertContains(chooser, 'value="it-pilot"')
        self.assertEqual(owner.get("/learn/courses/it-pilot/cafe/").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/courses/it-pilot/activities/cafe/", headers={
            "Authorization": "Bearer owner",
        }).status_code, 404)
        self.assertEqual(self.saved, [])

    def test_settings_offers_one_course_setting_in_polish_and_spanish(self):
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            for course in ("pl", "es"):
                with self.subTest(course=course):
                    self.token_users["owner"] = SupabaseUser(_OWNER, "owner@example.test", study_language=course)
                    browser = self.browser("owner")
                    self.assertNotContains(browser.get(reverse("profile")), "study-course-setting")
                    page = browser.get(reverse("system-settings"))
                    self.assertContains(page, 'study-course-setting" href="/profile/study-language/"', count=1)
                    self.assertNotContains(page, reverse("italian-pilot-home"))
                    picker = browser.get(reverse("study-language-preferences"))
                    self.assertContains(picker, 'value="it-pilot"')
                    self.assertContains(picker, f'value="{course}" selected')
            other = self.browser("other")
            self.assertNotContains(other.get(reverse("profile")), reverse("italian-pilot-home"))
            self.assertNotContains(other.get(reverse("study-language-preferences")), 'value="it-pilot"')

    def test_flag_failure_and_revocation_fail_closed(self):
        home = reverse("italian-pilot-home")
        owner = self.browser("owner")
        for value in ("", "not-a-uuid", _OTHER):
            with self.subTest(value=value), self.settings(ITALIAN_PILOT_OWNER_ID=value):
                self.assertEqual(owner.get(home).status_code, 404)
        with self.settings(STUDY_ACCOUNT_SYNC_ENABLED=False):
            self.assertEqual(owner.get(home).status_code, 404)

    def test_regular_pilot_roundtrip_and_retry_uses_the_dedicated_routes(self):
        owner = self.browser("owner")
        home = reverse("italian-pilot-home")
        first = reverse("italian-pilot-activity", args=["cafe"])
        second = reverse("italian-pilot-activity", args=["reading-menu"])
        landing = owner.get(home)
        self.assertEqual(landing["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("no-store", landing["Cache-Control"])
        self.assertContains(landing, "Готово: 0 / 134")
        self.assertContains(landing, f'href="{first}"')
        self.assertEqual(owner.post(first, {"selected_index": 0}).status_code, 403)
        self.assertEqual(owner.get(first).status_code, 200)
        csrf = owner.cookies["csrftoken"].value
        posted = owner.post(first, {"csrfmiddlewaretoken": csrf, "selected_index": 0})
        self.assertContains(posted, f'data-next-course-lesson href="{second}"')
        self.assertContains(owner.get(home), "Готово: 1 / 134")
        self.reject_save = True
        payload = {"csrfmiddlewaretoken": csrf, "answer": "UN TE\u0300"}
        retry = owner.post(second, payload)
        self.assertContains(retry, 'value="UN TE\u0300"', status_code=503)
        self.assertNotContains(retry, "data-next-course-lesson", status_code=503)
        self.assertNotIn("reading-menu", self.rows)
        self.reject_save = False
        self.assertEqual(owner.post(second, payload).status_code, 200)
        self.assertContains(owner.get(home), "Готово: 2 / 134")
        self.assertEqual(self.rows["reading-menu"].due_on, None)
        self.assertEqual(self.owner.study_language, "es")

    def test_reading_tab_keeps_one_catalogue_and_same_receipts(self):
        library = reverse("italian-pilot-reading")
        course = reverse("learn-hub")
        owner = self.browser("owner")
        self.assertIn("/login/", self.client.get(library)["Location"])
        self.assertEqual(self.browser("other").get(library).status_code, 404)
        self.assertRedirects(owner.get(library), reverse("study-language-preferences"),
                             fetch_redirect_response=False)
        from polskiflow.italian_pilot import select_italian_web
        from django.http import HttpResponse
        cookie_response = HttpResponse()
        select_italian_web(cookie_response, self.owner)
        owner.cookies.update(cookie_response.cookies)
        self.assertContains(owner.get(course), f'href="{course}" aria-current="page"')
        catalogue = owner.get(library)
        self.assertIn("no-store", catalogue["Cache-Control"])
        self.assertEqual(catalogue["X-Robots-Tag"], "noindex, nofollow")
        self.assertContains(catalogue, f'href="{library}" aria-current="page"')
        self.assertNotContains(catalogue, reverse("italian-pilot-activity", args=["cafe-listening"]))
        self.assertEqual(len(catalogue.context["activities"]), 27)
        entry = reverse("italian-pilot-activity", args=["reading-menu"])
        url = entry + "?origin=library&origin_id=it-pilot"
        self.assertContains(catalogue, url.replace("&", "&amp;"))
        self.assertContains(owner.get(url), f'href="{library}"')
        self.assertNotContains(owner.get(entry + "?origin=library&origin_id=es"), f'href="{library}"')
        csrf = owner.cookies["csrftoken"].value
        bad = owner.post(url, {"answer": "caffè", "csrfmiddlewaretoken": csrf})
        self.assertContains(bad, f'href="{library}"')
        self.assertEqual(self.saved, [])
        self.reject_save = True
        pending = owner.post(url, {"answer": "un tè", "csrfmiddlewaretoken": csrf})
        self.assertNotContains(pending, "data-next-course-lesson", status_code=503)
        self.assertIn("reading-menu", [row["id"] for row in catalogue.context["activities"]])
        self.assertNotIn("reading-menu", self.rows)
        self.reject_save = False
        done = owner.post(url, {"answer": "un tè", "csrfmiddlewaretoken": csrf})
        self.assertContains(done, f'class="primary-button" href="{library}"')
        self.assertEqual(self.rows["reading-menu"].lesson_id, "reading-menu")
        self.assertEqual(owner.get(library).context["completed_count"], 1)
        self.assertEqual(owner.get(course).context["completed_count"], 1)

    def test_dialogue_choices_branch_and_save_only_after_success(self):
        owner = self.browser("owner")
        dialogue = reverse("italian-pilot-activity", args=["cafe-takeaway"])
        reading = reverse("italian-pilot-activity", args=["reading-station"])
        self.assertContains(owner.get(dialogue), "Che cosa prende?")
        self.assertEqual(owner.post(dialogue, {"dialogue_reply": "0"}).status_code, 403)
        csrf = owner.cookies["csrftoken"].value

        def reply(choice, path=()):
            return owner.post(dialogue, {
                "csrfmiddlewaretoken": csrf, "dialogue_path": path, "dialogue_reply": choice,
            })

        self.assertContains(reply("2"), "Un tè?")
        self.assertContains(reply("0"), "Qui o da portare via?")
        self.assertContains(reply("1"), "Lo prende qui?")
        bad = reply("1", ("1",))
        self.assertContains(bad, "Qui al bar?")
        self.assertContains(bad, 'name="dialogue_path" value="1"')
        self.assertContains(reply("0", ("2",)), "Выбери один ответ.", status_code=400)
        self.assertContains(reply(["0", "1"]), "Выбери один ответ.", status_code=400)
        self.assertEqual(self.saved, [])

        self.reject_save = True
        failure = reply("0", ("1",))
        self.assertContains(failure, "Не удалось сохранить результат.", status_code=503)
        self.assertContains(failure, 'name="dialogue_reply" value="0" required checked', status_code=503)
        self.assertNotContains(failure, "data-next-course-lesson", status_code=503)
        self.assertEqual(self.rows, {})

        self.reject_save = False
        for path, choice in (("1", "0"), ("0", "1")):
            saved = reply(choice, (path,))
            self.assertContains(saved, "Perfetto, un caffè da portare via.")
            self.assertContains(saved, f'data-next-course-lesson href="{reading}"')
        self.assertEqual(set(self.rows), {"cafe-takeaway"})
        self.assertFalse(italian_pilot_course().supports_native("cafe-takeaway"))
        self.assertContains(owner.get(reading), "Giulia è alla stazione")
        self.assertContains(owner.post(reading, {"answer": "TRE", "csrfmiddlewaretoken": csrf}), "Урок завершён")
        self.assertEqual(set(self.rows), {"cafe-takeaway", "reading-station"})

    def test_station_reading_leads_to_ticket_phrase_then_to_three_turn_roleplay(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        reading, phrase, dialogue = [reverse("italian-pilot-activity", args=[key]) for key in (
            "reading-station", "station-ticket-phrase", "station-ticket-dialogue",
        )]
        owner.get(reading)
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        self.assertContains(owner.post(reading, {**token, "answer": "tre"}),
                            f'data-next-course-lesson href="{phrase}"')
        self.assertContains(owner.post(phrase, {**token, "answer": "Un biglietto per Roma, per favore."}),
                            "Попробовать снова")
        self.assertContains(owner.post(phrase, {**token, "answer": "Un biglietto per Firenze, per favore."}),
                            f'data-next-course-lesson href="{dialogue}"')
        self.assertContains(owner.get(reverse("practice-hub")), f'href="{dialogue}?practice_topic=')

        for first, second, question in (("1", "0", "Solo andata o andata e ritorno?"),
                                         ("2", "1", "Le serve anche il ritorno?")):
            with self.subTest(first=first):
                def reply(choice, *path):
                    return owner.post(dialogue, {**token, "dialogue_path": path, "dialogue_reply": choice})

                self.assertContains(reply(first), question)
                self.assertContains(reply(second, first), "Per oggi o per domani?")
                self.assertContains(reply("0", first, second), "Per domani, non per oggi?")
                self.assertContains(reply("1", first, second), "Ecco il biglietto:")
        self.assertEqual(set(self.rows), {"reading-station", "station-ticket-phrase", "station-ticket-dialogue"})
        self.assertFalse(italian_pilot_course().supports_native("station-ticket-dialogue"))
        self.assertFalse(italian_pilot_course().supports_native("station-ticket-phrase"))
        self.assertContains(owner.get(reverse("learning-history")), f'href="{dialogue}"', count=1)

    def test_explicit_practice_continues_within_topic_until_finished(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        listening, phrase, dialogue = [reverse("italian-pilot-activity", args=[key]) for key in
                                      ("cafe-listening", "cafe-phrase", "cafe-takeaway")]
        suffix = "?practice_topic=cafe"
        practice_page = reverse("practice-hub") + "?topic=cafe#package-topic-cafe"
        self.assertContains(owner.get(reverse("practice-hub"), {"topic": "cafe"}), listening + suffix)
        self.assertContains(owner.get(listening + suffix), practice_page)
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        forged = owner.post(listening + "?practice_topic=station", {**token, "answer": "caffè"})
        self.assertContains(forged, f'data-next-course-lesson href="{phrase}"')
        self.rows.clear()
        wrong = owner.post(listening + suffix, {**token, "answer": "wrong"})
        self.assertNotContains(wrong, "data-next-course-lesson")
        self.assertNotIn("cafe-listening", self.rows)
        self.reject_save = True
        pending = owner.post(listening + suffix, {**token, "answer": "caffè"})
        self.assertNotContains(pending, "data-next-course-lesson", status_code=503)
        self.assertNotIn("cafe-listening", self.rows)
        self.reject_save = False
        self.assertContains(owner.post(listening + suffix, {**token, "answer": "caffè"}),
                            f'data-next-course-lesson href="{phrase}{suffix}"')
        self.rows["cafe-phrase"] = StudyRow(lesson_id="cafe-phrase", completed_on=date(2026, 12, 12))
        self.assertContains(owner.post(listening + suffix, {**token, "answer": "caffè"}),
                            f'data-next-course-lesson href="{dialogue}{suffix}"')
        owner.post(dialogue + suffix, {**token, "dialogue_reply": "0"})
        result = owner.post(dialogue + suffix, {**token, "dialogue_reply": "1", "dialogue_path": ["0"]})
        self.assertContains(result, 'data-course-result')
        self.assertContains(result, f'class="primary-button" href="{practice_page}"', count=1)
        self.assertNotContains(result, "data-next-course-lesson")
        self.assertEqual(self.rows["cafe-takeaway"].lesson_id, "cafe-takeaway")

    def test_market_reading_price_phrase_and_card_payment_follow_one_web_path(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        keys = ("reading-market", "market-price-phrase", "market-card-request", "market-apples-dialogue")
        reading, phrase, writing, dialogue = [reverse("italian-pilot-activity", args=[key]) for key in keys]
        self.assertContains(owner.get(reverse("learn-hub")), f'href="{reading}"')
        practice = owner.get(reverse("practice-hub"))
        self.assertContains(practice, f'href="{phrase}?practice_topic=market"')
        self.assertContains(practice, f'href="{dialogue}?practice_topic=market"')
        self.assertNotContains(practice, f'href="{reading}"')

        owner.get(reading)
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        self.assertContains(owner.post(reading, {**token, "answer": "due"}),
                            "Попробовать снова")
        self.assertFalse(self.rows)
        self.assertContains(owner.post(reading, {**token, "answer": "3€"}),
                            f'data-next-course-lesson href="{phrase}"')
        self.assertContains(owner.post(phrase, {**token, "token_order": [0, 1, 2]}),
                            "Начни с Quanto costa")
        self.assertNotIn(keys[1], self.rows)
        self.assertContains(owner.post(phrase, {**token, "token_order": [2, 1, 0]}),
                            f'data-next-course-lesson href="{writing}"')
        self.assertContains(owner.post(writing, {**token, "answer": "Posso pagare con la carta?"}),
                            f'data-next-course-lesson href="{dialogue}"')

        def reply(choice, *path):
            return owner.post(dialogue, {**token, "dialogue_path": path, "dialogue_reply": choice})

        self.assertContains(reply("0"), "Mezzo chilo, non un chilo?")
        self.assertContains(reply("1"), "Come paga?")
        self.assertContains(reply("1", "1"), "In contanti, non con la carta?")
        self.assertNotIn(keys[3], self.rows)
        self.assertContains(reply("0", "1"), "Può avvicinare la carta qui.")
        self.assertContains(reply("2"), "Paga con la carta o in contanti?")
        self.assertContains(reply("1", "2"), "Può avvicinare la carta qui.")
        self.assertEqual(set(self.rows), set(keys))
        self.assertContains(owner.get(reverse("learning-history")), f'href="{dialogue}"', count=1)
        for key in keys:
            self.assertFalse(italian_pilot_course().supports_native(key))

    def test_directions_topic_saves_results_and_offers_phrase_review(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        keys = (
            "reading-directions", "directions-museum-phrase",
            "directions-museum-request", "directions-museum-dialogue",
        )
        reading, phrase, writing, dialogue = [
            reverse("italian-pilot-activity", args=[key]) for key in keys
        ]
        self.assertContains(owner.get(reverse("learn-hub")), f'href="{reading}"')
        self.assertContains(owner.get(reverse("practice-hub")), f'href="{dialogue}?practice_topic=')
        owner.get(reading)
        csrf = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        self.assertContains(owner.post(reading, {**csrf, "answer": "a destra"}), "Попробовать снова")
        self.assertFalse(self.rows)
        self.assertContains(owner.post(reading, {**csrf, "answer": "A sinistra"}),
                            f'data-next-course-lesson href="{phrase}"')
        self.assertContains(owner.post(phrase, {**csrf, "token_order": [1, 2, 0]}),
                            f'data-next-course-lesson href="{writing}"')
        result = owner.post(writing, {**csrf, "answer": "Scusi, dov'è il museo?"})
        self.assertContains(result, "Сохранить фразу")
        self.assertContains(result, f'data-next-course-lesson href="{dialogue}"')

        def reply(choice, *path):
            return owner.post(dialogue, {**csrf, "dialogue_path": path, "dialogue_reply": choice})

        self.assertContains(reply("1", "1"), "Al semaforo giri a sinistra.")
        self.assertNotIn(keys[3], self.rows)
        self.assertContains(reply("0", "2"), "accanto alla farmacia")
        self.assertEqual(self.saved, list(keys))
        self.assertContains(owner.get(reverse("learning-history")), f'href="{dialogue}"', count=1)

    def test_hotel_and_doctor_topics_share_the_course_completion_flow(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        csrf = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        cases = (
            {
                "keys": ("reading-hotel", "hotel-reservation-phrase",
                         "hotel-breakfast-request", "hotel-check-in-dialogue"),
                "reading": "sette",
                "order": [1, 2, 0],
                "writing": "A che ora è la colazione?",
                "mistake": "Vuole sapere l’orario della cena o della colazione?",
                "last_reply": "0",
            },
            {
                "keys": ("reading-doctor", "doctor-headache-phrase",
                         "doctor-symptom-request", "doctor-symptom-dialogue"),
                "reading": "martedì",
                "order": [2, 1, 0],
                "writing": "Da ieri ho mal di testa.",
                "mistake": "Ha detto che ha la febbre?",
                "last_reply": "1",
            },
        )
        for case in cases:
            with self.subTest(topic=case["keys"][0]):
                reading, phrase, writing, dialogue = [
                    reverse("italian-pilot-activity", args=[key]) for key in case["keys"]
                ]
                self.assertContains(owner.get(reverse("learn-hub")), f'href="{reading}"')
                self.assertContains(owner.get(reverse("practice-hub")), f'href="{dialogue}?practice_topic=')
                self.assertContains(owner.post(reading, {**csrf, "answer": case["reading"]}),
                                    f'data-next-course-lesson href="{phrase}"')
                self.assertContains(owner.post(phrase, {**csrf, "token_order": case["order"]}),
                                    f'data-next-course-lesson href="{writing}"')
                written = owner.post(writing, {**csrf, "answer": case["writing"]})
                self.assertContains(written, f'data-next-course-lesson href="{dialogue}"')
                save = reverse("italian-phrase-save", args=[case["keys"][2]])
                self.assertContains(written, f'action="{save}"')
                incorrect_reply = "1" if case["last_reply"] == "0" else "0"
                retry = owner.post(dialogue, {**csrf, "dialogue_path": ["1"], "dialogue_reply": incorrect_reply})
                self.assertContains(retry, case["mistake"])
                self.assertNotIn(case["keys"][3], self.rows)
                completed = owner.post(dialogue, {**csrf, "dialogue_path": ["1"], "dialogue_reply": case["last_reply"]})
                self.assertContains(completed, "Урок завершён")
                self.assertContains(owner.get(reverse("learning-history")), f'href="{dialogue}"', count=1)
        self.assertEqual(self.saved, [key for case in cases for key in case["keys"]])

    def test_new_listening_exercises_play_both_speeds_and_save_only_correct_results(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        practice = owner.get(reverse("practice-hub"))
        cases = (
            ("directions", "destra", "sinistra", "Al semaforo giri a sinistra."),
            ("hotel", "dieci", "7", "La colazione è dalle sette alle dieci."),
            ("doctor", "oggi", "ieri", "Ho mal di testa da ieri."),
            ("station", "tre", "4", "Il treno per Firenze parte dal binario quattro."),
            ("market", "tre", "2", "Vorrei due chili di mele, per favore."),
            ("introductions", "Roma", "Torino", "Mi chiamo Luca e abito a Torino."),
            ("daily-routine", "sette", "8", "Alle otto esco di casa."),
        )
        for topic, incorrect, answer, transcript in cases:
            with self.subTest(topic=topic):
                activity = f"{topic}-listening"
                url = reverse("italian-pilot-activity", args=[activity])
                self.assertContains(practice, f'href="{url}?practice_topic={topic}"')
                opened = owner.get(url)
                self.assertNotContains(opened, transcript)
                for speed in ("normal", "slow"):
                    asset = f"polskiflow/audio/italian/a1/{topic}-{speed}.mp3"
                    self.assertTrue(finders.find(asset))
                    self.assertContains(opened, f'aria-labelledby="package-audio-{speed}" src="{static(asset)}"')
                token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
                wrong = owner.post(url, {**token, "answer": incorrect})
                self.assertContains(wrong, "Попробовать снова")
                self.assertContains(wrong, f'value="{incorrect}"')
                self.assertNotContains(wrong, transcript)
                self.assertNotIn(activity, self.rows)
                correct = owner.post(url, {**token, "answer": answer})
                self.assertContains(correct, transcript)
                self.assertIn(activity, self.rows)
        history = owner.get(reverse("learning-history"))
        for topic, *_ in cases:
            url = reverse("italian-pilot-activity", args=[f"{topic}-listening"])
            self.assertContains(history, f'href="{url}"', count=1)

    def test_introductions_and_routine_start_with_reading_and_offer_review_phrases(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        cases = (
            ("reading-introductions", "introductions-listening", "introductions-name-phrase",
             "introductions-dialogue", "abito a Roma", "Roma", "Torino", [1, 3, 2, 0], "0"),
            ("reading-daily-routine", "daily-routine-listening", "daily-routine-time-phrase",
             "daily-routine-dialogue", "Laura si alza alle sette", "7:30", "otto", [1, 2, 0], "1"),
        )
        for reading_id, listening_id, phrase_id, dialogue_id, text, read_answer, audio_answer, order, reply in cases:
            with self.subTest(topic=reading_id):
                reading, listening, phrase, dialogue = [
                    reverse("italian-pilot-activity", args=[activity])
                    for activity in (reading_id, listening_id, phrase_id, dialogue_id)
                ]
                self.assertContains(owner.get(reading), text)
                self.assertContains(owner.post(reading, {**token, "answer": read_answer}),
                                    f'data-next-course-lesson href="{listening}"')
                self.assertContains(owner.post(listening, {**token, "answer": audio_answer}),
                                    f'data-next-course-lesson href="{phrase}"')
                ordered = owner.post(phrase, {**token, "token_order": order})
                self.assertContains(ordered, f'data-next-course-lesson href="{dialogue}"')
                save = reverse("italian-phrase-save", args=[phrase_id])
                self.assertContains(ordered, f'action="{save}"')
                dialogue_result = owner.post(dialogue, {**token, "dialogue_path": ["1"], "dialogue_reply": reply})
                self.assertContains(dialogue_result, "Урок завершён")
                self.assertContains(owner.get(reverse("learning-history")), f'href="{dialogue}"', count=1)
        self.assertEqual(len(self.rows), 8)

    def test_topic_check_is_optional_and_links_mistakes_without_saving(self):
        owner = self.browser("owner")
        url = reverse("italian-topic-check")
        practice = reverse("practice-hub")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(owner.get(url).status_code, 404)
        self.select_course(owner, "it-pilot")
        visitor = self.browser("other")
        visitor.cookies["web_italian_pilot"] = owner.cookies["web_italian_pilot"].value
        self.assertEqual(visitor.get(url).status_code, 404)
        self.assertContains(owner.get(practice), f'href="{url}"')
        self.assertNotContains(owner.get(reverse("learn-hub")), f'href="{url}"')
        opened = owner.get(url)
        self.assertContains(opened, "Без таймера и без записи в прогресс")
        self.assertIn("no-store", opened["Cache-Control"])
        self.assertNotContains(opened, "Верный ответ")
        self.assertNotContains(opened, "Что стоит повторить")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        answers = {"q1": "1", "q2": "0", "q3": "2", "q4": "1", "q5": "0", "q6": "2", "q7": "2", "q8": "1", "q9": "1", "q10": "2"}
        self.assertEqual(owner.post(url, answers).status_code, 403)

        for invalid in (
            {key: value for key, value in answers.items() if key != "q8"},
            {**answers, "q8": "7"},
            {**answers, "q2": ["0", "2"]},
        ):
            with self.subTest(invalid=invalid):
                response = owner.post(url, {**token, **invalid})
                self.assertContains(response, "Выбери один ответ в каждом вопросе", status_code=400)
                self.assertContains(response, 'name="q1" value="1" required checked', status_code=400)
                self.assertNotContains(response, "data-it-check-score", status_code=400)
                self.assertNotContains(response, "Верный ответ", status_code=400)

        mixed = owner.post(url, {**token, **answers, "q2": "1", "q4": "0", "q5": "1", "q6": "0", "q7": "0", "q8": "0"})
        self.assertContains(mixed, "Твой результат: 4 / 10")
        expected = reverse("italian-pilot-activity", args=["station-ticket-dialogue"])
        self.assertContains(mixed, f'href="{expected}"')
        self.assertContains(mixed, "Un biglietto per Bologna, solo andata.")
        self.assertNotContains(mixed, reverse("italian-pilot-activity", args=["market-apples-dialogue"]))
        directions = reverse("italian-pilot-activity", args=["directions-museum-dialogue"])
        self.assertContains(mixed, f'href="{directions}"')
        self.assertContains(mixed, "Al semaforo giro a destra, giusto?")
        for activity in ("hotel-check-in-dialogue", "doctor-symptom-dialogue", "reading-introductions", "daily-routine-dialogue"):
            reminder = reverse("italian-pilot-activity", args=[activity])
            self.assertContains(mixed, f'href="{reminder}"')
        correct = owner.post(url, {**token, **answers})
        self.assertContains(correct, "Твой результат: 10 / 10")
        self.assertNotContains(correct, "Что стоит повторить")
        self.assertContains(correct, "Пройти ещё раз")
        wrong = owner.post(url, {**token, "q1": "0", "q2": "1", "q3": "1", "q4": "2", "q5": "1",
                                 "q6": "0", "q7": "0", "q8": "0", "q9": "0", "q10": "0"})
        self.assertContains(wrong, "Твой результат: 0 / 10")
        self.assertEqual(wrong.content.count(b'class="package-dialogue-feedback package-check-mistake"'), 10)
        self.assertContains(wrong, reverse("italian-pilot-activity", args=["restaurant-dialogue"]))
        self.assertNotContains(owner.get(url), "data-it-check-score")
        self.assertEqual(self.saved, [])
        self.assertFalse(self.rows)

    def test_italian_streak_counts_distinct_completed_days_only(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        home, progress = reverse("home"), reverse("learning-history")
        today = date(2026, 12, 11)
        with patch("polskiflow.package_course_views.timezone.localdate", return_value=today):
            self.assertNotContains(owner.get(home), "data-package-streak")
            self.assertContains(owner.get(progress), "Серия занятий")
            self.rows.update({
                "typed-order": StudyRow("typed-order", completed_on=date(2026, 12, 8),
                                        due_on=date(2026, 12, 12), last_reviewed_on=today),
                "cafe-takeaway": StudyRow("cafe-takeaway", completed_on=date(2026, 12, 10)),
                "reading-station": StudyRow("reading-station", completed_on=date(2026, 12, 10)),
                "market-card-request": StudyRow("market-card-request", due_on=date(2026, 12, 12)),
                "not-in-catalog": StudyRow("not-in-catalog", completed_on=today),
                "reading-market": StudyRow("reading-market", completed_on=date(2026, 12, 12)),
            })
            for url in (home, progress):
                with self.subTest(url=url):
                    response = owner.get(url)
                    self.assertContains(response, "<strong>2</strong> дн. подряд")
                    self.assertContains(response, "data-streak-freeze")
                    self.assertContains(response, 'class="today-streak-dot is-active"', count=2)
                    self.assertContains(response, 'class="today-streak-dot is-today"', count=1)
                    self.assertContains(response, "За последние 7 дней: 2 дн. с занятиями")
            self.assertNotContains(owner.get(reverse("practice-hub")), "data-package-streak")
            self.assertNotContains(owner.get(reverse("italian-pilot-home")), "data-package-streak")
            self.rows["reading-market"] = StudyRow("reading-market", completed_on=today)
            self.assertContains(owner.get(home), "<strong>3</strong> дн. подряд")
            self.assertContains(owner.get(home), 'class="today-streak-dot is-active is-today"', count=1)
        with patch("polskiflow.package_course_views.timezone.localdate", return_value=date(2026, 12, 15)):
            self.assertNotContains(owner.get(home), "data-package-streak")
            self.assertContains(owner.get(progress), "<strong>0</strong> дн. подряд")
        with patch("polskiflow.package_course_views.load_study_rows", return_value=None):
            self.assertNotContains(owner.get(progress), "data-package-streak", status_code=503)
        self._mock("polskiflow.auth_views.update_study_language")
        self.select_course(owner, "es")
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            self.assertNotContains(owner.get(home), "data-package-streak")

    def test_phrase_review_reuses_existing_account_schedule_and_preserves_receipt(self):
        from dataclasses import replace
        from datetime import timedelta

        from polskiflow.italian_phrase_cards import PHRASES

        owner = self.browser("owner")
        key = "market-card-request"
        activity = reverse("italian-pilot-activity", args=[key])
        queue = reverse("italian-phrase-review")
        save = reverse("italian-phrase-save", args=[key])
        day = date(2026, 12, 11)
        tomorrow = day + timedelta(days=1)
        self.assertTrue(PHRASES.keys() <= italian_pilot_course().activities.keys())
        self.assertEqual(self.client.get(queue).status_code, 302)
        self.assertEqual(owner.get(queue).status_code, 404)
        self.select_course(owner, "it-pilot")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        self._mock("polskiflow.italian_review_views.load_study_rows", side_effect=self.load)
        self.assertContains(owner.get(queue), "Сохраняй фразы")
        self.assertNotContains(owner.get(activity), 'action="' + save + '"')
        self.assertEqual(owner.post(save, token).status_code, 404)
        self.assertEqual(owner.post(queue, {**token, "card": "cafe"}).status_code, 404)

        def rpc(path, auth, payload):
            self.assertEqual((path, auth), ("rpc/apply_study_lesson_action", "owner"))
            self.assertEqual(payload["p_study_language"], "it-pilot")
            self.assertEqual(payload["p_lesson_id"], key)
            today = date.fromisoformat(payload["p_today"])
            row = self.rows[key]
            if payload["p_action"] == "save":
                self.assertEqual(today, day)
                row = replace(row, due_on=tomorrow)
            else:
                self.assertEqual(payload["p_action"], "review")
                self.assertEqual(today, tomorrow)
                row = replace(row, due_on=today + timedelta(days=1), last_reviewed_on=today)
            self.rows[key] = row
            return [{"user_id": _OWNER, "study_language": "it-pilot", "lesson_id": key,
                     "completed_on": row.completed_on.isoformat(), "due_on": row.due_on.isoformat(),
                     "last_reviewed_on": row.last_reviewed_on.isoformat() if row.last_reviewed_on else None}]

        store = self._mock("polskiflow.study_review_store._request", side_effect=rpc)
        with patch("polskiflow.italian_review_views.timezone.localdate", return_value=day):
            self.assertContains(owner.post(activity, {**token, "answer": "Posso pagare con la carta?"}),
                                f'action="{save}"')
            self.assertEqual(self.rows[key].completed_on, day)
            self.assertEqual(owner.get(save).status_code, 405)
            self.assertEqual(owner.post(save, {}).status_code, 403)
            saved = owner.post(save, token, follow=True)
            self.assertContains(saved, "Фраза сохранена")
            self.assertContains(saved, reverse("italian-pilot-activity", args=["market-apples-dialogue"]))
            self.assertContains(owner.get(activity), "Фраза сохранена")
            self.assertContains(owner.get(reverse("practice-hub")), f'href="{queue}"')
            self.assertContains(owner.get(reverse("learning-history")), f'href="{queue}"', count=1)
            self.assertNotContains(owner.get(reverse("home")), f'href="{queue}"')
            self.assertContains(owner.get(queue), "На сегодня всё.")
            self.assertEqual(owner.post(save, token).status_code, 302)
            self.assertEqual(owner.post(queue, {**token, "card": key}).status_code, 302)
            self.assertEqual(store.call_count, 1)
        with patch("polskiflow.italian_review_views.timezone.localdate", return_value=tomorrow):
            self.assertContains(owner.get(reverse("home")), "Повторение фраз · 1")
            card = owner.get(queue)
            self.assertContains(card, "Можно оплатить картой?")
            self.assertContains(card, 'lang="it">Posso pagare con la carta?')
            self.assertIn("no-store", card["Cache-Control"])
            self.assertContains(owner.post(queue, {**token, "card": key}, follow=True), "На сегодня всё.")
            self.assertEqual(owner.post(queue, {**token, "card": key}).status_code, 302)
            self.assertEqual(store.call_count, 2)
            self.assertEqual(self.rows[key].completed_on, day)
            self.assertEqual(self.rows[key].due_on, date(2026, 12, 13))
            self.assertContains(owner.get(reverse("learning-history")), f'href="{activity}"', count=1)

    def test_phrase_review_keeps_retry_and_never_confirms_failed_write(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        token = {"csrfmiddlewaretoken": owner.cookies["csrftoken"].value}
        day = date(2026, 12, 11)
        key = "cafe-takeaway"
        queue = reverse("italian-phrase-review")
        save = reverse("italian-phrase-save", args=[key])
        self.rows[key] = StudyRow(key, completed_on=day)
        load = self._mock("polskiflow.italian_review_views.load_study_rows", side_effect=self.load)
        self._mock("polskiflow.italian_review_views.save_study_phrase", return_value=None)
        self._mock("polskiflow.italian_review_views.complete_study_review", return_value=None)
        with patch("polskiflow.italian_review_views.timezone.localdate", return_value=day):
            failed = owner.post(save, token)
            self.assertContains(failed, "Не удалось сохранить", status_code=503)
            self.assertNotContains(failed, "Фраза сохранена", status_code=503)
            self.assertContains(failed, f'action="{save}"', status_code=503)
            self.rows[key] = StudyRow(key, completed_on=day, due_on=day)
            failed = owner.post(queue, {**token, "card": key})
            self.assertContains(failed, "Не удалось сохранить", status_code=503)
            self.assertContains(failed, 'value="cafe-takeaway"', status_code=503)
            self.assertEqual(self.rows[key].due_on, day)
            load.side_effect = None
            load.return_value = None
            self.assertContains(owner.get(queue), "Не удалось загрузить повторение", status_code=503)

    def test_completed_pilot_links_back_to_pilot_not_the_active_language(self):
        owner = self.browser("owner")
        for lesson in italian_pilot_course().activities:
            self.rows[lesson] = StudyRow(lesson, completed_on=date(2026, 12, 10))
        home = reverse("italian-pilot-home")
        self.assertContains(owner.get(home), "Готово: 134 / 134")
        self.assertNotContains(owner.get(home), "data-study-today-primary")
        last = reverse("italian-pilot-activity", args=["cafe-phrase"])
        owner.get(last)
        response = owner.post(last, {"token_order": [1, 2, 0],
                                     "csrfmiddlewaretoken": owner.cookies["csrftoken"].value})
        self.assertContains(response, f'href="{home}"')
        self.assertNotContains(response, "data-next-course-lesson")

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True, ITALIAN_PILOT_OWNER_ID="")
    def test_open_web_pilot_shows_course_option_and_keeps_account_progress_separate(self):
        home = reverse("italian-pilot-home")
        lesson = reverse("italian-pilot-activity", args=["cafe"])
        other_rows = {}

        def load(token, owner, course):
            self.assertEqual(course, "it-pilot")
            self.assertEqual(owner, self.token_users[token].id)
            return self.rows if token == "owner" else other_rows

        def finish(token, owner, course, lesson, day):
            self.assertEqual((token, owner, course), ("other", _OTHER, "it-pilot"))
            return other_rows.setdefault(lesson, StudyRow(lesson_id=lesson, completed_on=day))

        with (patch("polskiflow.package_course_views.load_study_rows", side_effect=load),
              patch("polskiflow.package_course_views.finish_study_lesson", side_effect=finish),
              patch("polskiflow.spanish_pilot.spanish_study_state", return_value={})):
            guest = self.client.get(home)
            self.assertEqual(guest.status_code, 302)
            self.assertIn("/login/", guest["Location"])
            other = self.browser("other")
            self.assertNotContains(other.get(reverse("profile")), f'href="{home}"')
            self.assertContains(other.get(reverse("study-language-preferences")), 'value="it-pilot"')
            landing = other.get(home)
            self.assertContains(landing, "Ранний доступ")
            self.assertNotContains(landing, "Закрытый пилот")
            self.assertContains(landing, "Готово: 0 / 134")
            self.assertEqual(landing["X-Robots-Tag"], "noindex, nofollow")
            self.assertEqual(other.post(lesson, {"selected_index": 0}).status_code, 403)
            csrf = other.cookies["csrftoken"].value
            self.assertContains(other.post(lesson, {"selected_index": 0, "csrfmiddlewaretoken": csrf}),
                                "data-next-course-lesson")
            self.assertContains(other.get(home), "Готово: 1 / 134")
            self.assertContains(self.browser("owner").get(home), "Готово: 0 / 134")
            self.assertEqual(self.other.study_language, "es")
            self.assertIsNone(registered_package("it-pilot"))
            with self.settings(STUDY_ACCOUNT_SYNC_ENABLED=False):
                self.assertEqual(other.get(home).status_code, 404)
            with self.settings(STUDY_LANGUAGE_SWITCH_ENABLED=False):
                self.assertEqual(other.get(home).status_code, 404)


    def select_course(self, browser, code):
        url = reverse("study-language-preferences")
        browser.get(url)
        return browser.post(url, {
            "study_language": code, "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
        })

    def test_web_topic_categories_keep_future_topics_and_surface_order(self):
        topics = [{"id": topic_id, "open": topic_id == "new-topic"}
                  for topic_id in ("station", "market", "new-topic", "cafe")]
        categories = italian_topic_categories(topics, "pl")
        self.assertEqual([category["title"] for category in categories],
                         ["Jedzenie i zakupy", "Miasto i transport", "Inne tematy"])
        self.assertEqual([topic["id"] for topic in categories[0]["topics"]], ["market", "cafe"])
        self.assertEqual(categories[-1]["topics"], [topics[2]])
        self.assertTrue(categories[-1]["open"])
        self.assertEqual(italian_topic_categories([], "en"), [])

    def test_select_from_settings_then_advance_across_italian_sections(self):
        owner = self.browser("owner")
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            self.assertContains(owner.get(reverse("system-settings")), reverse("study-language-preferences"))
        with patch("polskiflow.auth_views.update_study_language") as update:
            selected = self.select_course(owner, "it-pilot")
            self.assertRedirects(selected, reverse("home"), fetch_redirect_response=False)
            update.assert_not_called()
        cookie = selected.cookies["web_italian_pilot"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(cookie["path"], "/")
        first = reverse("italian-pilot-activity", args=["cafe"])
        second = reverse("italian-pilot-activity", args=["reading-menu"])

        today = owner.get(reverse("home"))
        self.assertContains(today, 'data-course-id="it-pilot"')
        picker = reverse("study-language-preferences")
        self.assertContains(today, f'href="{picker}" data-study-course-picker', count=1)
        self.assertContains(today, f'data-study-today-primary href="{first}"', count=1)
        self.assertNotContains(today, "Твой основной курс не переключается.")
        self.assertNotContains(today, f'href="{second}"')
        self.assertIn("no-store", today["Cache-Control"])
        self.assertEqual(today["X-Robots-Tag"], "noindex, nofollow")

        learn = owner.get(reverse("learn-hub"))
        self.assertContains(learn, '<h3 id="package-course-tasks-title">Темы курса</h3>', html=True, count=1)
        categories = learn.context["topic_categories"]
        self.assertEqual([category["id"] for category in categories], ["daily", "food", "travel", "health", "services"])
        self.assertFalse(any(category["open"] for category in categories))
        learn_topics = [topic for category in categories for topic in category["topics"]]
        self.assertContains(learn, "Готово: 0 / 134")
        self.assertContains(owner.get(reverse("practice-hub")), 'aria-current="page" data-practice-tab="skills"')
        self.assertContains(owner.get(reverse("word-decks")), 'aria-current="page" data-practice-tab="words"')
        with patch("polskiflow.italian_review_views.load_study_rows", side_effect=self.load):
            self.assertContains(owner.get(reverse("italian-phrase-review")), 'aria-current="page" data-practice-tab="reviews"')
        self.assertNotContains(owner.get(reverse("practice-hub")), 'data-practice-tab="exam"')
        self.assertContains(learn, 'data-package-topic="cafe"', count=1)
        self.assertContains(learn, 'data-package-topic="station"', count=1)
        self.assertEqual(len(learn_topics), 27)
        self.assertCountEqual([topic["id"] for topic in learn_topics],
                              [topic["id"] for topic in italian_pilot_course().catalog.as_dict()["levels"][0]["topics"]])
        self.assertEqual(sum(len(x["activities"]) for x in learn_topics), 134)
        self.assertTrue(all(not topic["open"] and topic["goal"] for topic in learn_topics))
        self.assertContains(learn, "/practice/?topic=market#package-topic-market")
        self.assertContains(learn, "Узнать цену яблок")
        self.assertContains(learn, f'href="{second}"')
        practice = owner.get(reverse("practice-hub"))
        for key in ("cafe-listening", "cafe-phrase", "cafe-takeaway"):
            self.assertContains(practice, reverse("italian-pilot-activity", args=[key]))
        self.assertContains(practice, '<h3 id="package-course-tasks-title">Задания</h3>', html=True, count=1)
        self.assertContains(practice, 'data-package-topic="cafe"', count=1)
        self.assertEqual(sum(len(topic["activities"]) for category in practice.context["topic_categories"]
                             for topic in category["topics"]), 80)
        self.assertNotContains(practice, "Готово: 0 / 23")
        self.assertNotContains(practice, f'href="{first}"')
        market = owner.get(reverse("practice-hub"), {"topic": "market"})
        opened = [category for category in market.context["topic_categories"] if category["open"]]
        self.assertEqual([category["id"] for category in opened], ["food"])
        self.assertEqual([topic["id"] for topic in opened[0]["topics"] if topic["open"]], ["market"])
        unknown = owner.get(reverse("practice-hub"), {"topic": "not-a-topic"})
        self.assertFalse(any(category["open"] for category in unknown.context["topic_categories"]))
        self.assertContains(market, 'id="package-topic-market" open')
        activity = owner.get(reverse("italian-pilot-activity", args=["market-price-phrase"]))
        self.assertContains(activity, 'href="/practice/?topic=market#package-topic-market"')
        progress = owner.get(reverse("learning-history"))
        self.assertContains(progress, "Здесь появятся пройденные задания.")
        self.assertContains(progress, "Здесь число выполненных заданий, а не оценка уровня языка.")
        self.assertContains(owner.get(reverse("profile")), reverse("learning-history"))
        self.assertNotContains(owner.get(reverse("profile")), "profile-spanish-level")
        self.assertContains(owner.get(reverse("study-language-preferences")), 'value="it-pilot" selected')

        owner.get(first)
        complete = owner.post(first, {
            "csrfmiddlewaretoken": owner.cookies["csrftoken"].value, "selected_index": 0,
        })
        self.assertContains(complete, f'data-next-course-lesson href="{second}"')
        refreshed = owner.get(reverse("learn-hub"))
        food = next(category for category in refreshed.context["topic_categories"] if category["id"] == "food")
        self.assertEqual(next(topic["done"] for topic in food["topics"] if topic["id"] == "cafe"), 1)
        progress = owner.get(reverse("learning-history"))
        self.assertContains(progress, "<h1>Прогресс и история</h1>", count=1)
        self.assertContains(progress, 'id="italian-journal-title"', count=1)
        self.assertContains(progress, "Готово: 1 / 134")
        self.assertContains(progress, f'href="{first}"')
        self.assertNotContains(progress, f'href="{second}"')
        self.assertContains(owner.get(reverse("home")), f'data-study-today-primary href="{second}"')
        self.assertEqual(self.saved, ["cafe"])

        fresh_browser = self.browser("owner")
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            fresh_today = fresh_browser.get(reverse("home"))
            self.assertNotContains(fresh_today, 'data-course-id="it-pilot"')
            self.assertContains(fresh_today, f'href="{picker}" data-study-course-picker', count=1)
        chooser = fresh_browser.get(picker)
        self.assertContains(chooser, "Выбор итальянского сохраняется в этом браузере")
        self.assertContains(chooser, 'aria-describedby="italian-selection-scope"')
        self.assertRedirects(self.select_course(fresh_browser, "it-pilot"), reverse("home"), fetch_redirect_response=False)
        self.assertContains(fresh_browser.get(reverse("home")), f'data-study-today-primary href="{second}"')
        self.assertEqual(self.saved, ["cafe"])

        with patch("polskiflow.auth_views.update_study_language") as update:
            moved = self.select_course(owner, "es")
            self.assertRedirects(moved, reverse("home"), fetch_redirect_response=False)
            update.assert_called_once_with("owner", "es")
            self.assertEqual(moved.cookies["web_italian_pilot"]["max-age"], 0)
        with patch("polskiflow.spanish_pilot.spanish_study_state", return_value={}):
            self.assertNotContains(owner.get(reverse("home")), 'data-course-id="it-pilot"')
        self.assertRedirects(self.select_course(owner, "it-pilot"), reverse("home"), fetch_redirect_response=False)
        self.assertContains(owner.get(reverse("learning-history")), "Готово: 1 / 134")

    def test_inactive_course_deep_links_never_serve_foreign_content(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        spanish = reverse("spanish-reading-library")
        polish = reverse("reading-library")
        foreign_routes = (
            spanish, reverse("practice-pairs"), reverse("practice-shadowing"),
            reverse("unit-checkpoint", args=["pl", "a1", "unit-1"]),
            reverse("unit-checkpoint", args=["es", "a1", "unit-1"]),
        )
        for path in foreign_routes:
            with self.subTest(path=path):
                self.assertContains(owner.get(path), "Материал другого курса")
        self.assertContains(owner.get(polish), "Это материал польского курса")
        self.assertContains(owner.post(spanish, {
            "csrfmiddlewaretoken": owner.cookies["csrftoken"].value,
        }), "Материал другого курса", status_code=409)
        # Guest demos are intentionally a separate preview, not part of active course navigation.
        self.assertNotContains(owner.get(reverse("learn-hub")), f'href="{spanish}"')
        self.assertEqual(self.saved, [])

    @override_settings(ITALIAN_PILOT_OPEN_TO_LEARNERS=True)
    def test_selection_rejects_tampered_cookies_and_other_accounts_even_during_open_rollout(self):
        owner = self.browser("owner")
        selected = self.select_course(owner, "it-pilot")
        visitor = self.browser("other")
        visitor.cookies["web_italian_pilot"] = selected.cookies["web_italian_pilot"].value
        chooser = visitor.get(reverse("study-language-preferences"))
        self.assertContains(chooser, 'value="es" selected')
        self.assertNotContains(chooser, 'value="it-pilot" selected')
        owner.cookies["web_italian_pilot"] = selected.cookies["web_italian_pilot"].value + "tampered"
        self.assertContains(owner.get(reverse("study-language-preferences")), 'value="es" selected')

    def test_revocation_and_logout_clear_or_ignore_active_web_course(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        with self.settings(ITALIAN_PILOT_OWNER_ID=""):
            chooser = owner.get(reverse("study-language-preferences"))
            self.assertNotContains(chooser, 'value="it-pilot"')
            self.assertContains(chooser, 'value="es" selected')
            self.assertEqual(self.select_course(owner, "it-pilot").status_code, 400)
        visitor = self.browser("other")
        self.assertEqual(self.select_course(visitor, "it-pilot").status_code, 400)
        with patch("polskiflow.auth_views.sign_out") as sign_out:
            logout = owner.post(reverse("logout"), {
                "csrfmiddlewaretoken": owner.cookies["csrftoken"].value,
            })
        sign_out.assert_called_once_with("owner")
        self.assertEqual(logout.cookies["web_italian_pilot"]["max-age"], 0)

    def test_native_profile_and_bootstrap_ignore_web_pilot_preference(self):
        owner = self.browser("owner")
        self.select_course(owner, "it-pilot")
        headers = {"Authorization": "Bearer owner"}
        dashboard = DashboardProgress("Learner", "A1", 6, frozenset(), True)
        with patch("polskiflow.api_views.load_dashboard_progress", return_value=dashboard):
            profile = owner.get("/api/v1/me/profile/", headers=headers)
        spanish_rows = {"cafe": StudyRow("cafe", completed_on=date(2026, 12, 10))}
        with patch("polskiflow.api_views.load_study_rows", return_value=spanish_rows) as load:
            bootstrap = owner.get("/api/v1/me/bootstrap/?course=active", headers=headers)
        self.assertEqual(bootstrap.status_code, 200)
        self.assertEqual(bootstrap.json()["data"]["course_id"], "es")
        self.assertEqual(bootstrap.json()["data"]["progress"]["completed_lesson_count"], 1)
        load.assert_called_once_with("owner", _OWNER, "es")
        self.assertEqual(profile.status_code, 200)
        data = profile.json()["data"]["profile"]
        self.assertEqual(data["study_language"], "es")
        self.assertNotIn("it-pilot", data["available_study_languages"])
        self.assertNotIn("package_courses", data)
