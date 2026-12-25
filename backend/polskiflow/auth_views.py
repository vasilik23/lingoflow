"""Browser views for the transitional Django authentication flow."""

from collections import Counter
from dataclasses import replace
from datetime import datetime, time, timedelta, timezone as datetime_timezone
from functools import partial, wraps
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import redirect, render
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext, get_language
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST
from polskiflow.parallel_reads import parallel_reads
from polskiflow.domain.mistake_review_focus import FOCUS_ID_BY_PROMPT, REVIEW_FOCUS
from polskiflow.mistake_store import load_mistakes
from polskiflow.mistake_catalog import reviewable_mistake_prompts
from django.core import signing
from polskiflow.b2_listening_store import load_listening_results, save_listening_result
from polskiflow.domain.b2_listening_followup import attempt_state, grade as grade_b2_listening, followup as b2_listening_followup

from polskiflow.auth import (
    SupabaseAuthError,
    SupabaseUser,
    clear_auth_cookies,
    set_auth_cookies,
    sign_in,
    sign_out,
    sign_up,
    request_password_reset,
    resend_signup_confirmation,
    update_password,
    update_study_language,
    set_study_language_receipt,
    update_spanish_level,
    update_polish_exam_goal,
)
from polskiflow.auth_mail import mail_copy, report_mail_failure
from polskiflow.b1_mock_store import load_b1_mock_attempts
from polskiflow.canonical_host import email_callback_url
from polskiflow.utm import clear_utm_cookie, extract_utm, read_utm_cookie
from polskiflow.practice_preferences import excluded_practice_topics, persist_practice_topics, set_practice_topics
from polskiflow.practice_preference_store import save_practice_preferences
from polskiflow.domain.practice_recommendations import practice_recommendation
from polskiflow.domain.topic_journeys import journey
from polskiflow.domain.daily_goal import DAILY_GOAL_MINUTES, minutes_from_legacy_lessons, legacy_lessons_from_minutes
from polskiflow.content import course_topics, tasks
from polskiflow.study_languages import study_languages_context
from polskiflow import study_mode
from polskiflow.dictionary_store import load_personal_words
from polskiflow.italian_pilot import ITALIAN_PILOT_ID, clear_italian_web, italian_pilot_allowed, italian_public_entry_enabled, select_italian_web
from polskiflow.lesson_draft_store import load_latest_lesson_draft
from polskiflow.lesson_bookmark_store import load_lesson_bookmarks
from polskiflow.domain.auth_rate_limit import consume_auth_attempt
from polskiflow.domain.b1_exam_prep import attach_b1_mock_trends, b1_mock_total, build_b1_exam_prep, build_b1_module_results, overlay_latest_b1_mock
from polskiflow.domain.daily_plan import DAILY_TIME_MODES, build_daily_plan, count_due_words, daily_plan_progress
from polskiflow.domain.password_policy import password_error
from polskiflow.domain.writing_reinforcement import enrich_writing_prompts
from polskiflow.domain.course_catalog import (
    COMPLETION_FILTERS,
    DURATION_FILTERS,
    LESSON_KINDS,
    filter_course_topics,
)
from polskiflow.progress_store import (
    load_dashboard_progress, load_profile_display_name, load_profile_level,
    save_profile_display_name, save_profile_settings,
)
from polskiflow.today_snapshot_store import load_today_snapshot

_DEFAULT_TODAY_LOADERS = (
    load_dashboard_progress,
    load_personal_words,
    load_latest_lesson_draft,
    load_mistakes,
)
from polskiflow.privacy_export_store import load_privacy_export
from polskiflow.reading_bookmark_store import load_reading_bookmarks
from polskiflow.reminder_preference_store import load_reminder_preferences, save_reminder_preferences


PROFILE_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
WRITING_PROMPTS = {
    "A1": (
        {
            "id": "a1-introduce-yourself",
            "title": "Знакомство с собой",
            "task": "Напиши 30–50 слов о себе для нового курса польского: назови имя, откуда ты, где живёшь и что любишь делать в свободное время.",
            "hint": "Используй простые фразы «Mam na imię…», «Jestem z…», «Mieszkam w…», «Lubię…».",
            "genre": "Krótka prezentacja",
            "requirements": ("назвать имя и страну или город", "указать, где ты сейчас живёшь", "написать об одном увлечении"),
            "grammar_focus": ("глагол być", "местный падеж", "настоящее время"),
            "sample_answer": "Cześć! Mam na imię Marta i jestem z Czech. Teraz mieszkam w Krakowie i uczę się języka polskiego. Pracuję w małej firmie w centrum miasta. W wolnym czasie bardzo lubię czytać książki, pić kawę z przyjaciółmi i chodzić na spacery do parku.",
            "min_words": 30, "min_paragraphs": 1, "markers": ("mam na imię", "mieszkam"),
            "checklist": (
                "Я назвал имя и написал, откуда я.",
                "Я указал, где живу или чем занимаюсь.",
                "Я добавил фразу о своём увлечении или свободном времени.",
                "Я проверил формы глаголов być, mieszkać и lubić.",
            ),
        },
        {
            "id": "a1-cafe-order",
            "title": "Заказ в кафе",
            "task": "Напиши 25–45 слов для друга, который уже стоит в очереди в кафе: попроси напиток и что-нибудь перекусить, поблагодари и напиши, где ты сидишь.",
            "hint": "Помогут фразы «Poproszę…», «z mlekiem / bez cukru», «Dziękuję», «Siedzę przy…».",
            "genre": "Krótka wiadomość",
            "requirements": ("попросить конкретный напиток", "добавить еду или уточнение к заказу", "указать своё место и поблагодарить"),
            "grammar_focus": ("винительный падеж", "вежливая просьба", "предлоги места"),
            "sample_answer": "Cześć, Tomku! Czy możesz zamówić dla mnie dużą kawę z mlekiem bez cukru? Poproszę też jedną kanapkę z serem albo mały kawałek ciasta. Siedzę przy stoliku obok okna. Bardzo ci dziękuję!",
            "min_words": 25, "min_paragraphs": 1, "markers": ("poproszę", "dziękuję"),
            "checklist": (
                "Я ясно указал, какой напиток хочу заказать.",
                "Я добавил еду или уточнение (например, с молоком или без сахара).",
                "Я написал, где сижу, и вежливо поблагодарил.",
                "Я проверил винительный падеж после poproszę и zamówić.",
            ),
        },
        {
            "id": "a1-my-day",
            "title": "Мой обычный день",
            "task": "Опиши в 35–55 словах свой обычный будний день: во сколько ты встаёшь, что делаешь утром, днём и вечером.",
            "hint": "Используй слова времени «rano», «o ósmej», «po południu», «wieczorem» и глаголы в настоящем времени.",
            "genre": "Krótki opis dnia",
            "requirements": ("указать утреннее время и действие", "описать учёбу или работу днём", "написать, как проходит вечер"),
            "grammar_focus": ("настоящее время", "предлоги времени", "возвратные глаголы"),
            "sample_answer": "Codziennie rano wstaję o siódmej, jem śniadanie i piję herbatę. O ósmej jadę autobusem do pracy. Pracuję do szesnastej, a po południu robię zakupy w sklepie obok domu. Wieczorem gotuję kolację, uczę się polskiego i oglądam film. O jedenastej idę spać.",
            "min_words": 35, "min_paragraphs": 1, "markers": ("rano", "wieczorem"),
            "checklist": (
                "Я описал утро, день и вечер по порядку.",
                "В тексте есть конкретное время или части дня.",
                "Я использовал разные глаголы повседневных действий.",
                "Я проверил окончания глаголов настоящего времени в форме ja.",
            ),
        },
        {
            "id": "a1-friend-message",
            "title": "Короткое сообщение другу",
            "task": "Напиши 25–45 слов другу: поприветствуй его, предложи встретиться завтра после обеда, назови место и спроси, подходит ли время.",
            "hint": "Начни с «Cześć!», используй «jutro», «może spotkamy się…» и короткий вопрос в конце.",
            "genre": "SMS do znajomego",
            "requirements": ("поприветствовать друга", "предложить время и место встречи", "задать вопрос о подтверждении"),
            "grammar_focus": ("предлоги времени", "формы предложения", "вопросы"),
            "sample_answer": "Cześć, Aniu! Co słychać? Czy masz czas jutro po południu? Może spotkamy się o piątej w nowej kawiarni w centrum? Dawno nie rozmawialiśmy. Napisz proszę, czy ten termin ci pasuje. Do zobaczenia!",
            "min_words": 25, "min_paragraphs": 1, "markers": ("cześć", "jutro"),
            "checklist": (
                "Я поприветствовал друга в тёплом неофициальном тоне.",
                "Я указал день, время и место встречи.",
                "Я задал вопрос, удобно ли другу встретиться.",
                "Я проверил предлоги времени и правописание слов.",
            ),
        },
    ),
    "A2": (
        {
            "id": "a2-weekend-plans",
            "title": "Планы на выходные",
            "task": "Напиши 50–75 слов другу о своих планах на выходные: расскажи, чем займёшься в субботу и воскресенье, с кем проведёшь время и на что надеешься.",
            "hint": "Используй будущее время «w sobotę pojadę / będę odpoczywać», «w niedzielę planuję…» и раздели текст на два абзаца.",
            "genre": "Wiadomość do znajomego",
            "requirements": ("описать план на субботу", "добавить план на воскресенье", "упомянуть компанию или настроение"),
            "grammar_focus": ("будущее время", "предлоги времени", "согласование прилагательных"),
            "sample_answer": "Cześć, Kasiu! W ten weekend nareszcie będę mieć trochę wolnego czasu. W sobotę rano pojadę z bratem za miasto na długi spacer po lesie. Po południu planuję ugotować dobry obiad i odpocząć w domu.\n\nW niedzielę chcę pójść do kina na nowy polski film, a potem spotkać się z przyjaciółmi na kawie. Mam nadzieję, że pogoda będzie ładna. A jakie ty masz plany?",
            "min_words": 50, "min_paragraphs": 2, "markers": ("w sobotę", "planuję"),
            "checklist": (
                "Я описал планы и на субботу, и на воскресенье.",
                "Я указал, с кем и где проведу время.",
                "Текст разделён на два понятных абзаца.",
                "Я проверил формы будущего времени и предлоги с днями недели.",
            ),
        },
        {
            "id": "a2-doctor-message",
            "title": "Сообщение в поликлинику",
            "task": "Напиши 50–75 слов в регистратуру поликлиники: кратко опиши самочувствие, попроси записать тебя к врачу и уточни удобное время приёма.",
            "hint": "Используй вежливое обращение «Dzień dobry», слова «boli mnie… / mam gorączkę» и «Czy jest wolny termin…?».",
            "genre": "Wiadomość do recepcji",
            "requirements": ("вежливо обратиться в регистратуру", "назвать 1–2 симптома", "попросить запись и указать удобное время"),
            "grammar_focus": ("вежливая просьба", "предлоги времени", "окончания падежей"),
            "sample_answer": "Dzień dobry, od wczoraj źle się czuję. Boli mnie gardło, mam katar i lekką gorączkę. Chciałbym umówić się na wizytę do lekarza rodzinnego jeszcze w tym tygodniu.\n\nCzy mają Państwo wolny termin jutro rano między ósmą a jedenastą? Jeśli nie, mogę przyjść także w czwartek po południu. Proszę o krótką odpowiedź i potwierdzenie godziny wizyty. Z góry dziękuję, Marek Nowak.",
            "min_words": 50, "min_paragraphs": 2, "markers": ("dzień dobry", "wizyt"),
            "checklist": (
                "Я вежливо начал и закончил сообщение.",
                "Я коротко и понятно описал симптомы.",
                "Я попросил записать на приём и указал удобное время.",
                "Я проверил вежливые формы Państwo/proszę и окончания падежей.",
            ),
        },
        {
            "id": "a2-apartment-inquiry",
            "title": "Вопрос об аренде квартиры",
            "task": "Напиши 50–80 слов владельцу квартиры по объявлению: представься, задай два вопроса об условиях или цене и попроси договориться о просмотре.",
            "hint": "Помогут фразы «Piszę w sprawie ogłoszenia…», «Czy czynsz jest wliczony?», «Kiedy można obejrzeć mieszkanie?».",
            "genre": "Wiadomość do właściciela",
            "requirements": ("сослаться на объявление и кратко представиться", "задать два конкретных вопроса о квартире", "предложить договориться о просмотре"),
            "grammar_focus": ("официальное обращение", "вежливая просьба", "местный падеж"),
            "sample_answer": "Dzień dobry, piszę w sprawie ogłoszenia o wynajmie dwupokojowego mieszkania na Mokotowie. Jestem osobą pracującą, nie palę i szukam spokojnego miejsca na dłuższy czas.\n\nChciałabym zapytać, czy opłaty za wodę i prąd są już wliczone w cenę, oraz od kiedy mieszkanie jest wolne. Czy moglibyśmy umówić się w tym tygodniu, żeby obejrzeć lokal po godzinie siedemnastej? Dziękuję za odpowiedź, Anna Kowalska.",
            "min_words": 50, "min_paragraphs": 2, "markers": ("mieszkani", "obejrzeć"),
            "checklist": (
                "Я указал, по какому объявлению пишу, и кратко представился.",
                "Я задал два ясных вопроса о цене, счетах или сроке заселения.",
                "Я предложил договориться о просмотре квартиры.",
                "Я сохранил вежливый нейтральный тон и разделил текст на абзацы.",
            ),
        },
        {
            "id": "a2-party-invitation",
            "title": "Приглашение другу",
            "task": "Напиши 50–75 слов другу с приглашением на ужин или день рождения: укажи повод, день, время, адрес и попроси сообщить, сможет ли он прийти.",
            "hint": "Используй «Zapraszam Cię na…», «w sobotę o…», «Daj znać, czy…» и раздели повод и детали на абзацы.",
            "genre": "Zaproszenie",
            "requirements": ("назвать повод и пригласить друга", "указать дату, время и место", "попросить подтвердить участие"),
            "grammar_focus": ("неофициальное обращение", "предлоги времени", "винительный падеж"),
            "sample_answer": "Cześć, Pawle! W następną sobotę mam urodziny i organizuję małą kolację w moim nowym mieszkaniu. Bardzo serdecznie zapraszam Cię na spotkanie razem z kilkoma znajomymi z pracy.\n\nZaczynamy o osiemnastej przy ulicy Lipowej 12, mieszkanie 4. Nie musisz nic przynosić, bo przygotuję jedzenie i ciasto. Daj znać proszę do czwartku, czy będziesz mógł przyjść. Bardzo się ucieszę, jeśli się zobaczymy!",
            "min_words": 50, "min_paragraphs": 2, "markers": ("zapraszam", "daj znać"),
            "checklist": (
                "Я ясно назвал повод и пригласил друга.",
                "В приглашении есть день, время и адрес.",
                "Я попросил сообщить заранее, сможет ли друг прийти.",
                "Я проверил неофициальное обращение и предлоги времени.",
            ),
        },
    ),
    "B1": (
    {
        "id": "formal-request",
        "title": "Официальная просьба",
        "task": "Напиши 80–100 слов администратору курса: объясни, почему пропустишь занятие, попроси материалы и предложи новый срок сдачи задания.",
        "hint": "Начни с «Szanowna Pani / Szanowny Panie», раздели причины и просьбы на абзацы.",
        "genre": "E-mail formalny",
        "requirements": ("объяснить причину отсутствия", "попросить материалы", "предложить новый срок"),
        "grammar_focus": ("вежливая просьба", "будущее время", "официальное обращение", "окончания падежей"),
        "sample_answer": "Szanowna Pani, niestety nie mogę uczestniczyć w środowych zajęciach, ponieważ mam wtedy ważną wizytę lekarską, której nie mogę przełożyć. Czy mogłaby Pani przesłać mi materiały z lekcji oraz informację o pracy domowej? Chciałbym samodzielnie nadrobić cały temat. Nie zdążę jednak przygotować zadania do piątku, dlatego proszę o możliwość oddania go w następny poniedziałek. W weekend będę miał czas, żeby dokładnie je sprawdzić. Proszę o informację, czy taki termin będzie odpowiedni. Z góry dziękuję za pomoc i wyrozumiałość. Z poważaniem, Jan Kowalski",
        "min_words": 80, "min_paragraphs": 2, "markers": ("proszę", "termin"),
        "checklist": (
            "Я указал причину отсутствия, просьбу о материалах и новый срок.",
            "Обращение, просьба и завершение выдержаны в официальном регистре.",
            "Причина и просьбы разделены на понятные абзацы.",
            "Я проверил вежливые конструкции, окончания и формы будущего времени.",
        ),
    },
    {
        "id": "recommendation",
        "title": "Рекомендация места",
        "task": "Посоветуй другу польский город или место для выходных в 90–120 словах. Приведи минимум два аргумента и одно практическое предостережение.",
        "hint": "Используй связки «po pierwsze», «poza tym», «jednak» и заверши ясной рекомендацией.",
        "genre": "E-mail prywatny z rekomendacją",
        "requirements": ("назвать конкретное место", "привести два разных аргумента", "добавить практическое предостережение"),
        "grammar_focus": ("местный падеж", "согласование прилагательных", "формы совета", "связки аргументации"),
        "sample_answer": "Cześć Aniu! Polecam ci weekend w Toruniu, bo to naprawdę ciekawe miasto, które można spokojnie poznać w dwa dni. Po pierwsze, stare miasto jest piękne i większość zabytków można zwiedzić pieszo. Koniecznie zobacz ratusz i dom Kopernika. Poza tym warto odwiedzić planetarium oraz spróbować tradycyjnych pierników. Wieczorem nad Wisłą panuje spokojna atmosfera, więc można odpocząć po zwiedzaniu. Trzeba jednak wcześniej zarezerwować nocleg, bo w sezonie szybko brakuje wolnych miejsc. Najlepiej przyjechać pociągiem, ponieważ parking w centrum jest drogi. Zabierz też wygodne buty. Jestem pewien, że spodoba ci się to miasto!",
        "min_words": 90, "min_paragraphs": 2, "markers": ("po pierwsze", "polecam"),
        "checklist": (
            "Я назвал место, привёл два разных аргумента и одно предостережение.",
            "Каждый аргумент объясняет, почему место подходит другу.",
            "Связки помогают перейти от преимуществ к ограничению и рекомендации.",
            "Я проверил формы прилагательных, местный падеж и понятность совета.",
        ),
    },
    {
        "id": "opinion",
        "title": "Личное мнение",
        "task": "Ответь в 100–120 словах: лучше учиться самостоятельно или на курсах? Обозначь позицию, аргумент, контраргумент и вывод.",
        "hint": "Полезные рамки: «moim zdaniem», «z jednej strony», «z drugiej strony», «dlatego uważam, że…».",
        "genre": "Tekst argumentacyjny",
        "requirements": ("ясно обозначить позицию", "привести аргумент и контраргумент", "сформулировать вывод"),
        "grammar_focus": ("управление после связок", "условные конструкции", "сравнение", "связность абзацев"),
        "sample_answer": "Moim zdaniem kurs jest dobrym początkiem nauki języka, szczególnie dla osoby, która nie wie jeszcze, jak zaplanować regularną pracę. Z jednej strony samodzielna nauka daje dużą swobodę: można wybrać własne tempo, interesujące materiały i dogodną porę. Jest też zwykle tańsza, a w internecie łatwo znaleźć ćwiczenia. Z drugiej strony na kursie nauczyciel poprawia błędy, których uczeń sam nie zauważa, wyjaśnia trudne zasady i odpowiada na pytania. Grupa dodatkowo zachęca do rozmowy oraz systematycznej nauki. Wadą kursu jest stały plan, który nie każdemu pasuje. Najlepszym rozwiązaniem jest więc połączenie obu metod. Dlatego uważam, że warto chodzić na zajęcia, ale między spotkaniami trzeba również pracować samodzielnie.",
        "min_words": 100, "min_paragraphs": 2, "markers": ("moim zdaniem", "z drugiej strony"),
        "checklist": (
            "Моя позиция сформулирована ясно и поддержана конкретным аргументом.",
            "Контраргумент представлен честно, а вывод отвечает на исходный вопрос.",
            "Абзацы отделяют позицию, аргументы и итог друг от друга.",
            "Я проверил управление после связок и не повторяю одну формулировку.",
        ),
    },
    {
        "id": "congratulations",
        "title": "Поздравление",
        "task": "Напиши 50–70 слов польскому другу, который успешно сдал важный экзамен. Поздравь его, назови конкретный повод для радости и предложи вместе отметить событие.",
        "hint": "Сохрани тёплый неофициальный тон и используй «gratuluję», «cieszę się, że…», «może…». ",
        "genre": "Gratulacje",
        "requirements": ("поздравить с конкретным успехом", "выразить личную радость", "предложить способ отметить событие"),
        "grammar_focus": ("дательный падеж", "управление gratulować", "формы предложения", "неофициальное обращение"),
        "sample_answer": "Droga Olu! Serdecznie gratuluję Ci zdania egzaminu na prawo jazdy! Wiem, ile czasu poświęciłaś na naukę i jak bardzo stresowałaś się przed częścią praktyczną, dlatego naprawdę cieszę się z Twojego sukcesu. Zasłużyłaś na chwilę odpoczynku. Może spotkamy się w sobotę w naszej ulubionej kawiarni i razem uczcimy ten ważny dzień? Napisz, o której godzinie Ci pasuje. Jeszcze raz wielkie gratulacje! Ania",
        "min_words": 50, "min_paragraphs": 2, "markers": ("gratuluję", "cieszę się"),
        "checklist": (
            "Я ясно назвал успех и поздравил адресата именно с ним.",
            "Сообщение передаёт личную радость, а не состоит из общих фраз.",
            "Предложение отметить событие содержит конкретное действие.",
            "Я проверил управление gratulować, обращения и неофициальный тон.",
        ),
    },
    {
        "id": "announcement",
        "title": "Объявление",
        "task": "Напиши 50–70 слов для доски объявлений: ты ищешь человека для совместных разговоров по-польски. Укажи цель, удобное время, формат встреч и способ связи.",
        "hint": "Пиши коротко и конкретно: заголовок, ключевые условия и понятный призыв ответить.",
        "genre": "Ogłoszenie",
        "requirements": ("объяснить цель объявления", "указать время и формат встреч", "добавить способ связи"),
        "grammar_focus": ("безличные конструкции", "винительный падеж", "предлоги времени", "лаконичный регистр"),
        "sample_answer": "Partner do rozmów po polsku. Szukam osoby na poziomie B1, która chce regularnie ćwiczyć mówienie. Proponuję dwa spotkania w tygodniu, najlepiej we wtorki i czwartki po godzinie osiemnastej. Możemy rozmawiać online albo spotykać się w bibliotece w centrum. Każde spotkanie potrwa około czterdziestu minut. Interesują mnie podróże, filmy i życie w Polsce. Jeśli masz podobny cel, napisz do mnie: rozmowa@example.com.",
        "min_words": 50, "min_paragraphs": 2, "markers": ("szukam", "napisz"),
        "checklist": (
            "Из заголовка и начала сразу понятно, кого и зачем я ищу.",
            "Время, формат и длительность встреч указаны без противоречий.",
            "Читателю понятно, как связаться и что написать в ответ.",
            "Я проверил падежи после szukać, предлоги времени и краткость фраз.",
        ),
    },
    {
        "id": "description",
        "title": "Описание человека",
        "task": "Опиши в 90–120 словах человека, который многому тебя научил. Представь его, назови две черты характера, приведи конкретный пример и объясни его влияние на тебя.",
        "hint": "Связывай черту с примером: не только «jest cierpliwy», но и ситуация, которая это показывает.",
        "genre": "Opis osoby",
        "requirements": ("представить человека и ваши отношения", "показать две черты на конкретном примере", "объяснить влияние на себя"),
        "grammar_focus": ("творительный падеж", "согласование прилагательных", "относительные предложения", "прошедшее время"),
        "sample_answer": "Osobą, która wiele mnie nauczyła, jest mój starszy sąsiad, pan Marek. Poznaliśmy się kilka lat temu, kiedy pomagałem mu uporządkować ogród. Jest niezwykle cierpliwy i uważny. Gdy pierwszy raz próbowałem naprawić rower, nie zrobił tego za mnie. Spokojnie wyjaśnił każdy krok i pozwolił mi popełnić kilka błędów. Pan Marek jest też bardzo odpowiedzialny. Zawsze dotrzymuje słowa, nawet jeśli wymaga to dodatkowego wysiłku. Dzięki niemu zrozumiałem, że warto pracować dokładnie i nie rezygnować po pierwszej porażce. Dzisiaj, kiedy uczę się czegoś trudnego, przypominam sobie jego sposób działania. Staram się najpierw dobrze zrozumieć problem, a dopiero potem szukać szybkiego rozwiązania.",
        "min_words": 90, "min_paragraphs": 2, "markers": ("jest", "dzięki"),
        "checklist": (
            "Я представил человека и объяснил, откуда его знаю.",
            "Две черты характера подтверждены конкретным поступком или ситуацией.",
            "Завершение показывает, чему я научился и что во мне изменилось.",
            "Я проверил согласование прилагательных, творительный падеж и прошедшее время.",
        ),
    },
    {
        "id": "story",
        "title": "Короткая история",
        "task": "Опиши в 100–130 словах ситуацию, когда планы неожиданно изменились. Покажи последовательность событий, реакцию и итог.",
        "hint": "Свяжи события словами «najpierw», «nagle», «wtedy», «w końcu» и проверь формы прошедшего времени.",
        "genre": "Opowiadanie",
        "requirements": ("показать исходный план", "описать неожиданное изменение и реакцию", "завершить историю итогом"),
        "grammar_focus": ("прошедшее время", "вид глагола", "род глагольных форм", "временные связки"),
        "sample_answer": "W sobotę planowaliśmy wycieczkę w góry. Najpierw sprawdziliśmy pogodę, przygotowaliśmy plecaki i wcześnie rano pojechaliśmy na dworzec. Nagle usłyszeliśmy komunikat, że nasz pociąg został odwołany z powodu awarii. Byliśmy bardzo rozczarowani, ponieważ od dawna czekaliśmy na ten wyjazd, ale nie chcieliśmy od razu wracać do domu. Wtedy koleżanka zaproponowała spacer po nieznanej części miasta. Wsiedliśmy do pierwszego tramwaju i wysiedliśmy przy starym parku. Znaleźliśmy tam małe muzeum, a później świetną kawiarnię z ogrodem. Po południu zaczęło padać, więc długo rozmawialiśmy przy gorącej herbacie. W końcu spędziliśmy razem bardzo udany dzień, chociaż wszystko wyglądało inaczej, niż wcześniej planowaliśmy. Ta przygoda pokazała nam, że zmiana planu nie zawsze oznacza stracony czas.",
        "min_words": 100, "min_paragraphs": 2, "markers": ("najpierw", "w końcu"),
        "checklist": (
            "История показывает исходный план, неожиданное изменение, реакцию и итог.",
            "События расположены в понятной временной последовательности.",
            "Связки времени разнообразны и не заменяют описание самих событий.",
            "Я проверил вид, род и согласование глаголов прошедшего времени.",
        ),
    },
    ),
    "B2": (
        {
            "id": "source-comparison",
            "title": "Сравнение двух сообщений",
            "task": "Напиши 180–220 слов: сопоставь два сообщения об одном событии, отдели подтверждённые факты от оценок и сформулируй осторожный вывод.",
            "sources": (
                ("Źródło A · Komunikat urzędu miasta", "Od 1 maja w ścisłym centrum obowiązuje strefa ograniczonego ruchu. Urząd zapowiada dwa nowe parkingi przesiadkowe przy stacjach kolejowych oraz częstsze kursy autobusów w godzinach szczytu."),
                ("Źródło B · Komentarz lokalnego portalu", "Część przedsiębiorców obawia się spadku liczby klientów w pierwszych tygodniach zmian. Z kolei mieszkańcy bocznych ulic liczą na mniejszy hałas, choć zwracają uwagę, że jeden z parkingów będzie gotowy dopiero jesienią."),
            ),
            "hint": "Укажи источники и степень уверенности: «według», «źródło podaje», «prawdopodobnie», «nie można wykluczyć». ",
            "min_words": 180, "min_paragraphs": 3, "markers": ("według", "prawdopodobnie"),
            "checklist": (
                "Я сопоставил оба сообщения, а не пересказал их по очереди.",
                "Факты, оценки источников и мой осторожный вывод явно разделены.",
                "Степень уверенности соответствует доступным данным.",
                "Я проверил ссылки на источники, связность и нейтральный регистр.",
            ),
        },
        {
            "id": "reasoned-recommendation",
            "title": "Обоснованная рекомендация",
            "task": "Подготовь 180–220 слов для городской консультации: представь решение, два аргумента, существенное ограничение и ответ на возможное возражение.",
            "hint": "Организуй позицию связками «wprawdzie», «jednak», «co więcej», «biorąc to pod uwagę». ",
            "min_words": 180, "min_paragraphs": 3, "markers": ("wprawdzie", "biorąc to pod uwagę"),
            "checklist": (
                "Предложение содержит два самостоятельных аргумента и существенное ограничение.",
                "Я ответил на вероятное возражение, не искажая чужую позицию.",
                "Вывод следует из аргументов и подходит городской консультации.",
                "Я проверил сложные связки, управление и официальный регистр.",
            ),
        },
        {
            "id": "formal-summary",
            "title": "Итог деловой встречи",
            "task": "Напиши 160–200 слов участникам встречи: нейтрально подведи итог обсуждения, зафиксируй решение, ответственных и следующие сроки.",
            "hint": "Соблюдай официальный регистр и отделяй принятые решения от предложений, которые ещё обсуждаются.",
            "min_words": 160, "min_paragraphs": 3, "markers": ("ustalono", "termin"),
            "checklist": (
                "Я отделил обсуждавшиеся предложения от окончательно принятых решений.",
                "Для каждого действия понятны ответственный и срок.",
                "Итог легко просмотреть благодаря абзацам и ясному порядку информации.",
                "Я проверил безличные конструкции, даты и нейтральный деловой тон.",
            ),
        },
        {
            "id": "critical-review",
            "title": "Критическая рецензия",
            "task": "Напиши 200–240 слов о книге или фильме: кратко представь произведение, интерпретируй один приём, оцени его эффект и обоснуй рекомендацию.",
            "hint": "Не пересказывай весь сюжет; связывай наблюдение и интерпретацию через «dzięki temu», «można odczytać jako», «sugeruje». ",
            "min_words": 200, "min_paragraphs": 3, "markers": ("dzięki temu", "polecam"),
            "checklist": (
                "Краткое введение даёт контекст, но не пересказывает весь сюжет.",
                "Я назвал конкретный приём и объяснил его эффект на примере.",
                "Итоговая рекомендация опирается на проведённый анализ.",
                "Я проверил оценочную лексику, связность и единый регистр рецензии.",
            ),
        },
    ),
    "C1": (
        {
            "id": "c1-policy-brief",
            "title": "Аналитическая записка (C1)",
            "task": "Напиши 220–260 слов для экспертного обсуждения: оцени предложение по изменению городской мобильности, сопоставь выгоды и издержки, обозначь риски внедрения и сформулируй условную рекомендацию.",
            "hint": "Выстраивай аргументацию через «z jednej strony», «tym niemniej», «w konsekwencji», «pod warunkiem że».",
            "genre": "Notatka analityczna",
            "requirements": ("сформулировать тезис и рамку анализа", "взвесить минимум два аргумента и ограничение", "завершить условной рекомендацией"),
            "grammar_focus": ("сложные союзы уступки и следствия", "безличные обороты", "официально-аналитический регистр"),
            "min_words": 220, "min_paragraphs": 3, "markers": ("z jednej strony", "w konsekwencji"),
            "checklist": (
                "Тезис и критерии оценки ясно заданы уже в первом абзаце.",
                "Ограничения и риски представлены без упрощения позиции оппонентов.",
                "Рекомендация содержит конкретные условия пилотного внедрения.",
                "Я проверил сложные связки, управление и единый аналитический стиль.",
            ),
        },
        {
            "id": "c1-editorial-polemic",
            "title": "Публицистическая колонка (C1)",
            "task": "Напиши 220–260 слов в формате колонки мнений о влиянии алгоритмов на чтение новостей: обозначь спорный тезис, разбери скрытое допущение и предложи более взвешенный взгляд.",
            "hint": "Используй маркеры «warto podkreślić», «niemniej jednak», «z perspektywy odbiorcy».",
            "genre": "Felieton / komentarz",
            "requirements": ("представить предмет спора", "разобрать контраргумент без ярлыков", "сделать точный публицистический вывод"),
            "grammar_focus": ("оценочные конструкции без резкости", "сложноподчинённые предложения", "лексическая вариативность"),
            "min_words": 220, "min_paragraphs": 3, "markers": ("warto podkreślić", "niemniej jednak"),
            "checklist": (
                "Полемика направлена на аргументы, а не на личности.",
                "Различаются факты, интерпретации и авторская оценка.",
                "Стиль остаётся живым и одновременно точным.",
                "Я проверил пунктуацию при вводных словах и причастных оборотах.",
            ),
        },
    ),
    "C2": (
        {
            "id": "c2-critical-synthesis",
            "title": "Критический синтез источников (C2)",
            "task": "Напиши 260–320 слов: сопоставь два противоположных подхода к регулированию ИИ в образовании, раскрой их методологические допущения, введи необходимые оговорки и обоснуй собственную синтетическую позицию.",
            "hint": "Опирайся на точные маркеры нюансировки: «należy jednak zastrzec», «w ostatecznym rozrachunku», «nie sposób pominąć».",
            "genre": "Synteza krytyczna",
            "requirements": ("синтезировать подходы без механического пересказа", "выявить скрытые предпосылки и границы применимости", "сформулировать выверенный итоговый вывод"),
            "grammar_focus": ("высокая стилевая точность", "модальность оговорок", "синтаксическое разнообразие"),
            "min_words": 260, "min_paragraphs": 4, "markers": ("należy jednak zastrzec", "w ostatecznym rozrachunku"),
            "checklist": (
                "Источники сопоставлены по проблемам, а не пересказаны по очереди.",
                "Оговорки точно ограничивают масштаб выводов.",
                "Логические переходы между абзацами прозрачны и не перегружены.",
                "Я проверил точность терминологии, коллокаций и регистра C2.",
            ),
        },
        {
            "id": "c2-register-transformation",
            "title": "Редакционная трансформация регистра (C2)",
            "task": "Напиши 240–300 слов: преобразуй сухой технический вывод о модернизации энергосети в убедительное и одновременно честное публичное обращение к жителям, сохранив все существенные оговорки и сроки.",
            "hint": "Сочетай ясность и ответственность за точность через «zważywszy na», «podsumowując», «w praktyce oznacza to».",
            "genre": "Komunikat ekspercki",
            "requirements": ("перевести экспертные ограничения на понятный язык без искажения смысла", "сохранить сроки и условия", "выдержать уважительный, не менторский тон"),
            "grammar_focus": ("переключение регистра", "точность формулировок", "избегание канцеляризмов"),
            "min_words": 240, "min_paragraphs": 3, "markers": ("zważywszy na", "podsumowując"),
            "checklist": (
                "Упрощение формы не привело к потере технических оговорок.",
                "Тон остаётся партнёрским и избегает канцелярских штампов.",
                "Читатель сразу понимает практические последствия и сроки.",
                "Я проверил ритм фраз, сочетаемость и точность терминов.",
            ),
        },
    ),
}

LISTENING_ITEMS = (
    {"id": "tecza", "audio": "polskiflow/audio/tecza.ogg", "options": ("tęcza", "część", "ciężar"), "answer": "tęcza", "hint": "Слышны носовое ę и сочетание cz: tę-cza."},
    {"id": "wrobel", "audio": "polskiflow/audio/wrobel.ogg", "options": ("wróbel", "wybór", "wrona"), "answer": "wróbel", "hint": "Начальное wr- и ó /u/ помогают узнать слово wróbel."},
    {"id": "mysz", "audio": "polskiflow/audio/mysz.ogg", "options": ("my", "mysz", "miś"), "answer": "mysz", "hint": "Финальный шипящий sz отличает mysz от my и miś."},
)

LISTENING_DIALOGUE = {
    "title": "Встреча перед поездкой",
    "level": "A1–A2",
    "lines": (
        "Cześć, Aniu! O której jedziemy jutro do Krakowa?",
        "Pociąg odjeżdża o ósmej piętnaście. Spotkajmy się o ósmej przed kasą numer trzy.",
        "Dobrze. Kupię bilety przez internet i przyniosę kawę.",
        "Świetnie, a ja wezmę kanapki. Do zobaczenia rano!",
    ),
    "questions": (
        {
            "id": "dialogue_main",
            "prompt": "О чём договорились собеседники?",
            "options": ("Встретиться перед поездкой в Краков", "Купить продукты вечером", "Посетить кассу после работы"),
            "answer": "Встретиться перед поездкой в Краков",
            "explanation": "Они уточняют поезд, время и место встречи перед поездкой в Краков.",
        },
        {
            "id": "dialogue_detail",
            "prompt": "Где они встретятся?",
            "options": ("В поезде", "Перед кассой номер три", "В кафе на вокзале"),
            "answer": "Перед кассой номер три",
            "explanation": "Аня говорит: «Spotkajmy się o ósmej przed kasą numer trzy».",
        },
    ),
}

LISTENING_B1 = {
    "title": "Zmiana planu sąsiedzkiego spotkania",
    "level": "B1",
    "lines": (
        "Dzień dobry, tu Marta z rady osiedla. Dzwonię w sprawie sobotniego spotkania mieszkańców.",
        "Ponieważ prognoza zapowiada silny deszcz, nie spotkamy się w parku, lecz w sali biblioteki przy ulicy Lipowej.",
        "Zaczynamy bez zmian o jedenastej. Najpierw porozmawiamy o nowym placu zabaw, a potem podzielimy się zadaniami przy organizacji pikniku.",
        "Proszę przynieść swoje propozycje i, jeśli to możliwe, potwierdzić udział do piątku wieczorem. Dziękuję i do zobaczenia.",
    ),
    "questions": (
        {
            "id": "b1_listening_reason",
            "prompt": "Почему изменили место встречи?",
            "options": ("Из-за прогноза сильного дождя", "Из-за ремонта библиотеки", "Из-за изменения времени"),
            "answer": "Из-за прогноза сильного дождя",
            "explanation": "Марта связывает перенос из парка с прогнозом сильного дождя.",
        },
        {
            "id": "b1_listening_plan",
            "prompt": "Что участники обсудят сначала?",
            "options": ("Новый детский игровой комплекс", "Распределение задач на пикнике", "Расписание библиотеки"),
            "answer": "Новый детский игровой комплекс",
            "explanation": "Слово «najpierw» вводит первый пункт встречи — новый plac zabaw.",
        },
        {
            "id": "b1_listening_action",
            "prompt": "Что Марта просит сделать до вечера пятницы?",
            "options": ("Подтвердить участие", "Принести еду на пикник", "Позвонить в библиотеку"),
            "answer": "Подтвердить участие",
            "explanation": "Фраза «potwierdzić udział do piątku wieczorem» прямо задаёт действие и срок.",
        },
    ),
}

LISTENING_B2 = {
    "title": "Pilotaż pracy hybrydowej",
    "level": "B2",
    "lines": (
        "Choć część zespołu proponowała całkowitą pracę zdalną, kierownictwo zdecydowało się na trzymiesięczny pilotaż modelu hybrydowego.",
        "We wtorki wszyscy będą spotykać się w biurze, żeby wspólnie planować projekty, natomiast w pozostałe dni miejsce pracy będzie można wybrać samodzielnie.",
        "Warunkiem udziału jest przestrzeganie zasad bezpieczeństwa danych, zwłaszcza podczas korzystania z sieci poza firmą.",
        "Po zakończeniu pilotażu pracownicy wypełnią anonimową ankietę, a zarząd podejmie ostateczną decyzję na podstawie jej wyników.",
    ),
    "questions": (
        {
            "id": "b2_listening_model",
            "prompt": "Какой формат работы будет тестировать компания?",
            "options": ("Гибридный формат в течение трёх месяцев", "Полностью удалённую работу без срока", "Четырёхдневную рабочую неделю"),
            "answer": "Гибридный формат в течение трёх месяцев",
            "explanation": "Руководство выбрало трёхмесячный пилот гибридного формата, а не полностью удалённую работу.",
        },
        {
            "id": "b2_listening_tuesday",
            "prompt": "Для чего вся команда будет приезжать в офис по вторникам?",
            "options": ("Для индивидуальных собеседований", "Для совместного планирования проектов", "Для обучения правилам безопасности"),
            "answer": "Для совместного планирования проектов",
            "explanation": "Оборот «żeby wspólnie planować projekty» прямо называет цель встреч по вторникам.",
        },
        {
            "id": "b2_listening_decision",
            "prompt": "На чём будет основано окончательное решение руководства?",
            "options": ("На результатах анонимного опроса", "На количестве дней в офисе", "На отчёте службы безопасности"),
            "answer": "На результатах анонимного опроса",
            "explanation": "После пилота сотрудники заполнят анонимную анкету, и её результаты станут основанием решения.",
        },
    ),
}


def select_cefr_level(request: HttpRequest, profile_level: str) -> str:
    """Prefer an explicit valid filter, otherwise use the learner's level."""

    fallback_level = (
        profile_level.upper()
        if isinstance(profile_level, str) and profile_level.upper() in PROFILE_LEVELS
        else "A1"
    )
    requested_level = request.GET.get("level")
    if requested_level is None:
        return fallback_level
    requested_level = requested_level.upper()
    return requested_level if requested_level in PROFILE_LEVELS else fallback_level


def require_browser_user(view):
    @wraps(view)
    def protected(request: HttpRequest, *args, **kwargs):
        if request.supabase_user is None:
            login_url = reverse("login")
            query = urlencode({"next": request.get_full_path()})
            return redirect(f"{login_url}?{query}")
        return view(request, *args, **kwargs)

    return protected


def _spanish_study_destination(next_url: str) -> bool:
    from polskiflow.spanish_lessons import LESSONS

    path = urlsplit(next_url).path
    return path == reverse("spanish-guest-demo") or any(path == reverse(lesson.route) for lesson in LESSONS)


def _italian_start_url():
    return reverse("study-language-preferences") + "?start=italian"


def _italian_study_destination(next_url):
    return next_url == _italian_start_url() or next_url == reverse("italian-guest-demo")


def _english_study_destination(next_url: str) -> bool:
    return urlsplit(next_url).path == reverse("english-guest-demo")


_RECOVERY_RETURN_COOKIE = "web_recovery_return"
_RECOVERY_RETURN_SALT = "lingoflow.web-recovery-return"
# Keep the course destination for a same-browser recovery without changing
# Supabase's approved callback URL or storing an email or token.
_RECOVERY_RETURN_AGE = 3600


def _signup_confirmation_url(request: HttpRequest, destination: str) -> str:
    """Use the same safe, canonical entry link for first and repeat messages."""
    query = urlencode({"next": destination})
    return email_callback_url(request, f"{reverse('login')}?{query}")


def _signed_in_destination(next_url: str, user: SupabaseUser) -> str:
    # Old resend emails can still send Spanish learners to Polish-only setup.
    if (study_mode.enabled() and user.study_language in study_mode.available_codes()
            and user.study_language != "pl" and urlsplit(next_url).path == reverse("onboarding")):
        return reverse("home")
    return next_url


@require_http_methods(["GET", "HEAD", "POST"])
def login_view(request: HttpRequest) -> HttpResponse:
    next_url = _safe_next(request)
    italian_start = italian_public_entry_enabled() and _italian_study_destination(next_url)
    if request.supabase_user is not None:
        return redirect(_italian_start_url() if italian_start else "home")
    if italian_start:
        next_url = _italian_start_url()
    context = {"mode": "login", "next": next_url, "confirmation_next": next_url}
    if italian_start:
        context["guest_demo_url"] = reverse("italian-guest-demo")
    if settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS and _spanish_study_destination(next_url):
        context["guest_demo_url"] = reverse("spanish-guest-demo")
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        if not email or not password:
            context["error"] = "Укажите email и пароль"
        elif not (rate := consume_auth_attempt(request, "login", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/form.html", rate[1])
        else:
            try:
                session = sign_in(email, password)
            except SupabaseAuthError as error:
                context["error"] = str(error)
                context["email"] = email
                context["confirmation_pending"] = (
                    error.code == "email_not_confirmed" or str(error) == "Email not confirmed"
                )
                if context["confirmation_pending"]:
                    context["mail_hint"] = mail_copy("hint")
            else:
                response = redirect(_signed_in_destination(next_url, session.user))
                if italian_start and italian_pilot_allowed(session.user):
                    response = redirect("home")
                    select_italian_web(response, session.user)
                set_auth_cookies(response, session)
                return response
    return render(request, "auth/form.html", context)


@require_http_methods(["GET", "POST"])
def register_view(request: HttpRequest) -> HttpResponse:
    if request.supabase_user is not None:
        return redirect("home")

    next_url = _safe_next(request)
    destination = next_url if next_url != "/" else reverse("onboarding")
    context = {"mode": "register", "next": next_url}
    language = "pl"
    available = study_mode.available_codes()
    italian_signup = italian_public_entry_enabled()
    registration_codes = available | ({ITALIAN_PILOT_ID} if italian_signup else set())
    if study_mode.enabled():
        requested_course = request.GET.get("course", "").strip()
        suggested = (
            requested_course if requested_course in registration_codes
            else ITALIAN_PILOT_ID if italian_signup and _italian_study_destination(next_url)
            else "en" if "en" in registration_codes and _english_study_destination(next_url)
            else "es" if _spanish_study_destination(next_url) else "pl"
        )
        language = request.POST.get("study_language", suggested) if request.method == "POST" else suggested
        if request.method != "POST" and language not in registration_codes:
            language = "pl"
        context["study_choice"] = study_mode.preference_context(request, selected=language, signup=True)
        context["spanish_guest_available"] = "es" in available
        context["italian_guest_available"] = italian_signup
        context["english_guest_available"] = "en" in available
        if language == ITALIAN_PILOT_ID and italian_signup:
            context["guest_demo_url"] = reverse("italian-guest-demo")
            destination = _italian_start_url()
        elif language == "es" and "es" in available:
            context["guest_demo_url"] = reverse("spanish-guest-demo")
            destination = next_url if suggested == "es" else reverse("home")
        elif language == "en" and "en" in available:
            context["guest_demo_url"] = reverse("english-guest-demo")
            destination = reverse("home")
        elif suggested != "pl" or _italian_study_destination(next_url):
            destination = reverse("onboarding")
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        context["email"] = email
        if not email or not password:
            context["error"] = "Укажите email и пароль"
        elif error := password_error(password):
            context["error"] = error
        elif study_mode.enabled() and language not in registration_codes:
            context["error"] = context["study_choice"]["copy"]["invalid"]
        elif not (rate := consume_auth_attempt(request, "register", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/form.html", rate[1])
        else:
            try:
                welcome_login = _signup_confirmation_url(request, destination)
                options: dict[str, object] = {"study_language": "pl" if language == ITALIAN_PILOT_ID else language} if study_mode.enabled() else {}
                if utm := (extract_utm(request) or read_utm_cookie(request)):
                    options["utm"] = utm
                session = sign_up(
                    email, password, email_redirect_to=welcome_login, **options
                )
            except SupabaseAuthError as error:
                category = report_mail_failure("register", error)
                context["error"] = mail_copy("limited") if category == "email_rate_limit" else str(error)
            else:
                if session is None:
                    context["message"] = (
                        "Аккаунт создан. Подтвердите email, затем войдите."
                    )
                    context["mail_hint"] = mail_copy("hint")
                    context["confirmation_pending"] = True
                    context["confirmation_next"] = destination
                else:
                    response = redirect(destination)
                    if language == ITALIAN_PILOT_ID and italian_pilot_allowed(session.user):
                        response = redirect("home")
                        select_italian_web(response, session.user)
                    set_auth_cookies(response, session)
                    clear_utm_cookie(response)
                    return response
    return render(request, "auth/form.html", context)


@require_http_methods(["GET", "POST"])
def forgot_password(request: HttpRequest) -> HttpResponse:
    context = {"mode": "forgot", "next": _safe_next(request)}
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        context["email"] = email
        if not email:
            context["error"] = "Укажите email"
        elif not (rate := consume_auth_attempt(request, "forgot", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/recovery.html", rate[1])
        else:
            try:
                request_password_reset(email, email_callback_url(request, reverse("reset-password")))
            except SupabaseAuthError as error:
                report_mail_failure("forgot", error)
            context["mail_status"] = mail_copy("forgot")
            context["mail_hint"] = mail_copy("hint")
            response = _no_store(render(request, "auth/recovery.html", context))
            destination = context["next"]
            if (destination != "/" and destination.startswith("/") and not destination.startswith("//")
                    and "\\" not in destination and len(destination) <= 1024):
                response.set_signed_cookie(
                    _RECOVERY_RETURN_COOKIE, destination, salt=_RECOVERY_RETURN_SALT,
                    max_age=_RECOVERY_RETURN_AGE, path=reverse("reset-password"),
                    secure=settings.AUTH_COOKIE_SECURE, httponly=True, samesite="Lax",
                )
            else:
                response.delete_cookie(_RECOVERY_RETURN_COOKIE, path=reverse("reset-password"), samesite="Lax")
            return response
    return _no_store(render(request, "auth/recovery.html", context))


@require_http_methods(["GET", "POST"])
def reset_password(request: HttpRequest) -> HttpResponse:
    destination = request.get_signed_cookie(
        _RECOVERY_RETURN_COOKIE, default="/", salt=_RECOVERY_RETURN_SALT, max_age=_RECOVERY_RETURN_AGE,
    )
    context = {"mode": "reset", "next": destination}
    if request.method == "POST":
        token = request.POST.get("recovery_token", "")
        context["recovery_token"] = token
        password = request.POST.get("password", "")
        confirmation = request.POST.get("password_confirmation", "")
        if not token:
            context["error"] = "Ссылка восстановления недействительна или устарела"
        elif password != confirmation:
            context["error"] = "Пароли не совпадают"
        elif error := password_error(password):
            context["error"] = error
        else:
            try:
                update_password(token, password)
            except SupabaseAuthError as error:
                context["error"] = str(error)
            else:
                query = {"password_reset": 1}
                if destination != "/":
                    query["next"] = destination
                response = redirect(f"{reverse('login')}?{urlencode(query)}")
                response.delete_cookie(_RECOVERY_RETURN_COOKIE, path=reverse("reset-password"), samesite="Lax")
                clear_auth_cookies(response)
                response["Cache-Control"] = "private, no-store"
                return response
    return _no_store(render(request, "auth/recovery.html", context))


@require_http_methods(["GET", "POST"])
def resend_confirmation(request: HttpRequest) -> HttpResponse:
    next_url = _safe_next(request)
    context = {"mode": "resend", "next": next_url}
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        context["email"] = email
        if not email:
            context["error"] = "Укажите email"
        elif not (rate := consume_auth_attempt(request, "resend", email))[0]:
            return _auth_rate_limit_response(request, context, "auth/recovery.html", rate[1])
        else:
            try:
                resend_signup_confirmation(email, _signup_confirmation_url(request, next_url))
            except SupabaseAuthError as error:
                report_mail_failure("resend", error)
            context["mail_status"] = mail_copy("resend")
            context["mail_hint"] = mail_copy("hint")
    return _no_store(render(request, "auth/recovery.html", context))


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    if request.supabase_access_token:
        try:
            sign_out(request.supabase_access_token)
        except SupabaseAuthError:
            pass
    response = redirect("login")
    clear_auth_cookies(response)
    clear_italian_web(response, request)
    return response


@require_http_methods(["GET", "HEAD"])
def home(request: HttpRequest) -> HttpResponse:
    if request.supabase_user is None:
        return _no_store(login_view(request))
    catalog = tasks()
    account = (request.supabase_access_token, request.supabase_user.id)
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    snapshot = None
    if (
        load_dashboard_progress,
        load_personal_words,
        load_latest_lesson_draft,
        load_mistakes,
    ) == _DEFAULT_TODAY_LOADERS:
        snapshot = load_today_snapshot(*account, fallback_name)
    if snapshot is not None:
        plan_result = _build_daily_plan_result(
            request, catalog, snapshot.dashboard, snapshot.personal_words
        )
        draft = snapshot.latest_draft
        mistake_rows = snapshot.mistakes
    else:
        plan_result, draft, mistake_rows = parallel_reads(
            partial(_daily_plan, request, catalog),
            partial(load_latest_lesson_draft, *account),
            partial(load_mistakes, *account),
        )
    dashboard, lesson_tasks, completed_count, progress_percent, plan_minutes, due_words = plan_result
    polish_exam_goal = request.supabase_user.polish_exam_goal
    b1_module_results = build_b1_module_results(
        dashboard.recent_completion_results, catalog
    ) if polish_exam_goal and dashboard.level == "B1" and dashboard.available else ()
    b2_followup = None
    weekly_mock_attempted = False
    weekly_mock_score = None
    previous_week_mock_score = None
    if polish_exam_goal and dashboard.level == "B1":
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        previous_week = (
            timezone.make_aware(datetime.combine(week_start - timedelta(days=7), time.min)),
            timezone.make_aware(datetime.combine(week_start, time.min)),
        )
        mock_attempts, previous_attempts = parallel_reads(
            partial(load_b1_mock_attempts, *account, limit=1),
            partial(load_b1_mock_attempts, *account, limit=1, window=previous_week),
        )
        if previous_attempts:
            previous_week_mock_score = b1_mock_total(previous_attempts[0])
        if mock_attempts:
            value = mock_attempts[0].get("attempted_at")
            try:
                timestamp = parse_datetime(value) if isinstance(value, str) else None
            except ValueError:
                timestamp = None
            if timestamp and timezone.is_aware(timestamp):
                attempted_on = timezone.localdate(timestamp)
                weekly_mock_attempted = attempted_on <= today and attempted_on.isocalendar()[:2] == today.isocalendar()[:2]
        if weekly_mock_attempted:
            weekly_mock_score = b1_mock_total(mock_attempts[0])
    elif dashboard.level == 'B2':
        listening_results, excluded = parallel_reads(
            partial(load_listening_results, request.supabase_access_token, request.supabase_user.id),
            partial(excluded_practice_topics, request),
        )
        if listening_results and 'remote-work' not in excluded:
            b2_followup = b2_listening_followup(listening_results[0])
            if b2_followup and b2_followup["passed"]:
                b2_followup = None
    weekly_mock_delta = None
    if weekly_mock_score and previous_week_mock_score:
        delta = weekly_mock_score["correct"] - previous_week_mock_score["correct"]
        weekly_mock_delta = f"{delta:+d}" if delta else "0"
    lesson_map = {item["id"]: item for item in catalog}
    mistakes = reviewable_mistake_prompts(mistake_rows)
    mistake_count = len(mistakes)
    recommended_focus = None
    focus_counts = Counter(
        FOCUS_ID_BY_PROMPT[prompt] for prompt in mistakes.values() if prompt in FOCUS_ID_BY_PROMPT
    )
    if focus_counts:
        focus_id = min(focus_counts, key=lambda key: (-focus_counts[key], key))
        recommended_focus = {
            "id": focus_id, "title": REVIEW_FOCUS[focus_id][0], "count": focus_counts[focus_id],
        }
    draft_lesson = lesson_map.get(draft.get("lesson_id")) if isinstance(draft, dict) else None
    resume_lesson = None
    if draft_lesson and draft_lesson["id"] not in dashboard.all_completed_lesson_ids:
        try:
            step = max(1, int(draft.get("step_index", 0)) + 1)
        except (TypeError, ValueError):
            step = 1
        resume_lesson = {**draft_lesson, "step": step}
    raw_recent = dashboard.recent_daily_completion_counts[-7:]
    if len(raw_recent) < 7:
        raw_recent = (0,) * (7 - len(raw_recent)) + tuple(raw_recent)
    recent_7_days = tuple(
        {"count": count, "active": count > 0, "is_today": idx == 6}
        for idx, count in enumerate(raw_recent)
    )
    streak_strip_labels = {
        "ru": "Активность за последние 7 дней",
        "pl": "Aktywność z ostatnich 7 dni",
        "en": "Activity over the last 7 days",
    }
    locale_code = (get_language() or "ru").split("-", 1)[0]
    level_tasks = [item for item in catalog if item.get("level") == dashboard.level]
    level_total = len(level_tasks)
    level_completed = sum(1 for item in level_tasks if item["id"] in dashboard.all_completed_lesson_ids)
    level_progress = (
        {
            "level": dashboard.level,
            "completed": level_completed,
            "total": level_total,
            "percent": round((level_completed / level_total) * 100),
            "label": {
                "ru": f"Уровень {dashboard.level} · {level_completed} из {level_total}",
                "pl": f"Poziom {dashboard.level} · {level_completed} z {level_total}",
                "en": f"Level {dashboard.level} · {level_completed} of {level_total}",
            }.get(locale_code, f"Уровень {dashboard.level} · {level_completed} из {level_total}"),
        }
        if dashboard.available and level_total
        else None
    )
    from polskiflow.adaptive_plan import build_adaptive_recommendation
    from polskiflow.practical_repeat import polish_repeat

    adaptive_recommendation = build_adaptive_recommendation(
        dashboard=dashboard,
        lesson_map=lesson_map,
        mistake_count=mistake_count,
        recommended_focus=recommended_focus,
        due_words=due_words,
        locale=locale_code,
    )
    practical_repeat = polish_repeat(
        dashboard, lesson_map, today=timezone.now().astimezone(datetime_timezone.utc).date(), locale=locale_code,
        exclude=(
            (adaptive_recommendation or {}).get("url"),
            reverse("lesson", args=[resume_lesson["id"]]) if resume_lesson else None,
        ),
    )
    from polskiflow.content import flashcards
    from polskiflow.domain.flashcard_audio import flashcard_audio_url

    audio_lessons = [item["id"] for item in lesson_tasks if item.get("kind") == "words" and not item["completed"]]
    audio_prefetch = [
        url for lesson_id in audio_lessons[:2] for card in flashcards(lesson_id)[:2]
        if (url := flashcard_audio_url(card["polish"]))
    ]
    return _no_store(render(
        request,
        "home.html",
        {
            "user": request.supabase_user,
            "dashboard": dashboard,
            "recent_7_days": recent_7_days,
            "pwa_audio_prefetch": audio_prefetch,
            "streak_strip_label": streak_strip_labels.get(locale_code, streak_strip_labels["ru"]),
            "streak_freeze_label": {
                "ru": "Заморозка сохранила серию", "pl": "Zamrożenie uratowało serię",
                "en": "A freeze saved your streak",
            }.get(locale_code, "Заморозка сохранила серию"),
            "level_progress": level_progress,
            "adaptive_recommendation": adaptive_recommendation,
            "practical_repeat": practical_repeat,
            "tasks": lesson_tasks,
            "daily_start_task": next((task for task in lesson_tasks if not task["completed"]), lesson_tasks[0] if lesson_tasks else None),
            "completed_count": completed_count,
            "progress_percent": progress_percent,
            "plan_minutes": plan_minutes,
            "plan_estimated_minutes": daily_plan_progress(lesson_tasks)["estimated_minutes"],
            "completed_estimated_minutes": daily_plan_progress(lesson_tasks)["completed_estimated_minutes"],
            "plan_time_modes": DAILY_TIME_MODES,
            "resume_lesson": resume_lesson,
            "mistake_count": mistake_count,
            "polish_repeat_count": _combined_repeat_count(due_words, mistake_count, mistake_rows),
            "polish_due_words": due_words or 0,
            "polish_exam_goal": polish_exam_goal,
            "recommended_focus": recommended_focus,
            "weekly_mock_attempted": weekly_mock_attempted,
            "weekly_mock_score": weekly_mock_score,
            "previous_week_mock_score": previous_week_mock_score,
            "weekly_mock_delta": weekly_mock_delta,
            "b2_followup": b2_followup,
            "b1_exam_prep": build_b1_exam_prep(
                timezone.localdate(), b1_module_results
            )
            if polish_exam_goal and dashboard.level == "B1"
            else None,
        },
    ))


@require_browser_user
def daily_tasks(request: HttpRequest) -> HttpResponse:
    query = request.GET.urlencode()
    target = reverse("home")
    if query:
        target = f"{target}?{query}"
    return redirect(f"{target}#daily-tasks")


@require_browser_user
@require_http_methods(["GET", "POST"])
def practice_hub(request: HttpRequest) -> HttpResponse:
    """Keep optional training modes discoverable without bloating the course catalog."""
    if request.method == "POST":
        if request.POST.get("form_action") == "polish_exam_goal":
            value = request.POST.get("polish_exam_goal")
            if value not in {"on", "off"}:
                return _no_store(HttpResponse(status=400))
            exam_page = request.POST.get("return_to") == "b1-exam-prep"
            target = reverse("b1-exam-prep" if exam_page else "practice-hub")
            anchor = "#exam-preference" if exam_page else ""
            try:
                update_polish_exam_goal(request.supabase_access_token, value == "on")
            except SupabaseAuthError:
                return _no_store(redirect(f"{target}?exam_goal_error=1{anchor}"))
            return _no_store(redirect(f"{target}{anchor}"))
        response = redirect("practice-hub")
        response["Cache-Control"] = "private, no-store"
        if not persist_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on"):
            return _no_store(redirect(f"{reverse('system-settings')}?practice_sync_error=1#practice-topics-settings"))
        return response
    excluded_topics = excluded_practice_topics(request)
    account = (request.supabase_access_token, request.supabase_user.id)
    dashboard, words, mistakes = parallel_reads(
        partial(load_dashboard_progress, *account, (request.supabase_user.email or "ученик").split("@", 1)[0]),
        partial(load_personal_words, *account),
        partial(load_mistakes, *account),
    )
    now = timezone.localdate()
    due_words = count_due_words(words, now) if words is not None else None
    mistake_count = len(reviewable_mistake_prompts(mistakes))
    polish_exam_goal = request.supabase_user.polish_exam_goal
    recommendation = practice_recommendation(dashboard.level, now, excluded_topics)
    if recommendation and not polish_exam_goal and recommendation["href"].startswith("/exam/b1/"):
        recommendation = None
    if dashboard.level == 'B2' and 'remote-work' not in excluded_topics:
        results = load_listening_results(request.supabase_access_token, request.supabase_user.id)
        followup = b2_listening_followup(results[0]) if results else None
        if followup and not followup['passed']:
            recommendation = {'title': 'Повторить аудирование B2' if followup['due'] else followup['title'],
                              'href': followup['repeat_href'] if followup['due'] else followup['href']}
    from polskiflow.practice_drills import drill_copy
    return _no_store(render(request, "practice.html", {
        "exclude_remote_work": "remote-work" in excluded_topics,
        "drill_copy": drill_copy(),
        "recommendation": recommendation,
        "polish_repeat_count": _combined_repeat_count(due_words, mistake_count, mistakes),
        "polish_due_words": due_words,
        "polish_mistake_count": mistake_count if mistakes is not None else None,
        "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
    }))


def _combined_repeat_count(due_words, mistake_count, mistakes):
    if due_words is None or mistakes is None:
        return None
    return due_words + mistake_count


@require_browser_user
def learn_hub(request: HttpRequest) -> HttpResponse:
    """Open the Polish course; the Spanish study surface is handled by middleware."""
    return _no_store(redirect("course"))


@require_browser_user
def study_languages(request: HttpRequest) -> HttpResponse:
    """List available languages, or open the active course selector."""
    if study_mode.enabled():
        return _no_store(redirect("study-language-preferences"))
    return _no_store(render(request, "study_languages.html", {
        "language_picker": study_languages_context(),
    }))


@require_browser_user
@require_http_methods(["GET", "POST"])
def study_language_preferences(request: HttpRequest) -> HttpResponse:
    if not study_mode.enabled():
        raise Http404
    from polskiflow.package_level import PACKAGE_COURSE_LEVELS, package_course_level, set_package_course_level
    from polskiflow.spanish_level import set_spanish_level_receipt, spanish_level_preference

    italian_start = request.GET.get("start") == "italian" and italian_pilot_allowed(request.supabase_user)
    context = study_mode.preference_context(request, web=True, selected=ITALIAN_PILOT_ID if italian_start else None)
    active_code = ITALIAN_PILOT_ID if italian_start else study_mode.active_web_code(request)
    if active_code == "es":
        selected_level = spanish_level_preference(request) or "A1"
    elif active_code in {"it-pilot", "en"}:
        selected_level = package_course_level(request, active_code)
    else:
        selected_level = load_profile_level(request.supabase_access_token, request.supabase_user.id) or "A1"
    status = 200
    if request.method == "POST":
        language = request.POST.get("study_language")
        requested_level = request.POST.get("level", "").strip().upper()
        destination = _polish_mode_return_to(request) if language == "pl" else reverse("home")
        if language == ITALIAN_PILOT_ID and italian_pilot_allowed(request.supabase_user):
            response = redirect("home")
            select_italian_web(response, request.supabase_user)
            if requested_level in PACKAGE_COURSE_LEVELS:
                set_package_course_level(response, request, ITALIAN_PILOT_ID, requested_level)
            return _no_store(response)
        if language not in (course["code"] for course in context["courses"]):
            context["error"] = context["copy"]["invalid"]
            status = 400
        elif language == "pl" and requested_level and requested_level not in PROFILE_LEVELS:
            context["error"] = "Выберите уровень от A1 до C2"
            status = 400
        elif language in {"es", "en"} and requested_level and requested_level not in PACKAGE_COURSE_LEVELS:
            context["error"] = "Выберите уровень от A1 до B2"
            status = 400
        else:
            try:
                update_study_language(request.supabase_access_token, language)
                if language == "es" and requested_level in PACKAGE_COURSE_LEVELS:
                    update_spanish_level(request.supabase_access_token, requested_level)
            except SupabaseAuthError:
                context["error"] = context["copy"]["error"]
                status = 503
            else:
                if language == "pl" and requested_level in PROFILE_LEVELS:
                    dashboard = load_dashboard_progress(
                        request.supabase_access_token,
                        request.supabase_user.id,
                        (request.supabase_user.email or "ученик").split("@", 1)[0],
                    )
                    save_profile_settings(
                        request.supabase_access_token,
                        request.supabase_user.id,
                        None,
                        requested_level,
                        dashboard.daily_goal_lessons,
                    )
                response = redirect(destination)
                if language == "es" and requested_level in PACKAGE_COURSE_LEVELS:
                    set_spanish_level_receipt(response, request, requested_level)
                elif language == "en" and requested_level in PACKAGE_COURSE_LEVELS:
                    set_package_course_level(response, request, "en", requested_level)
                set_study_language_receipt(response, request, language)
                clear_italian_web(response, request)
                return _no_store(response)
    return _no_store(render(request, "study_language_preferences.html", {
        "study_choice": context,
        "italian_first_start": italian_start,
        "profile_levels": PROFILE_LEVELS,
        "selected_course_level": selected_level,
    }, status=status))


def _polish_mode_return_to(request):
    target = request.POST.get("return_to", "")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        return reverse("home")
    try:
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or resolve(parts.path).url_name not in study_mode.POLISH_RETURN_ROUTES:
            return reverse("home")
    except (Resolver404, ValueError):
        return reverse("home")
    return target


@require_browser_user
def b1_exam_prep(request: HttpRequest) -> HttpResponse:
    """Show an honest study surface aligned with the official adult B1 format."""
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token, request.supabase_user.id, fallback_name
    )
    module_results = build_b1_module_results(
        dashboard.recent_completion_results if dashboard.available else (), tasks()
    )
    mock_attempts = load_b1_mock_attempts(
        request.supabase_access_token, request.supabase_user.id, limit=8
    )
    latest_mock = mock_attempts[0] if mock_attempts else None
    module_results = overlay_latest_b1_mock(module_results, latest_mock)
    module_results = attach_b1_mock_trends(module_results, mock_attempts or [])
    return render(
        request,
        "b1_exam_prep.html",
        {
            "exam_prep": build_b1_exam_prep(timezone.localdate(), module_results),
            "b1_mode": request.GET.get("mode") if request.GET.get("mode") in {"today", "skill"} else "",
            "open_results": request.GET.get("results") == "1",
            "module_results": module_results,
            "results_available": dashboard.available or mock_attempts is not None,
            "has_mock_result": latest_mock is not None,
            "polish_exam_goal": request.supabase_user.polish_exam_goal,
            "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
        },
    )


@require_browser_user
@require_http_methods(["GET", "POST"])
def onboarding(request: HttpRequest) -> HttpResponse:
    """Give a new learner one short, reversible setup step."""
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token, request.supabase_user.id, fallback_name
    )
    suggested_level = request.GET.get("suggested_level", dashboard.level)
    if suggested_level not in PROFILE_LEVELS:
        suggested_level = dashboard.level
    form = {
        "daily_goal_minutes": request.POST.get("daily_goal_minutes", str(dashboard.daily_goal_minutes)),
        "display_name": request.POST.get("display_name", dashboard.display_name).strip(),
        "level": request.POST.get("level", suggested_level).upper(),
        "daily_goal_lessons": request.POST.get(
            "daily_goal_lessons", str(dashboard.daily_goal_lessons)
        ),
    }
    error = ""
    if request.method == "POST":
        if not form["display_name"] or len(form["display_name"]) > 80:
            error = "Укажи имя длиной до 80 символов."
        elif form["level"] not in PROFILE_LEVELS:
            error = "Выбери уровень от A1 до C2."
        else:
            try:
                daily_goal = int(form["daily_goal_lessons"])
            except (TypeError, ValueError):
                daily_goal = 0
            minute_goal = form["daily_goal_minutes"]
            if "daily_goal_minutes" in request.POST and minute_goal not in {str(value) for value in DAILY_GOAL_MINUTES}:
                error = "Выбери цель 10, 15 или 30 минут."
            elif "daily_goal_minutes" not in request.POST and daily_goal not in (1, 2, 3, 4):
                error = "Выбери дневную цель от одного до четырёх уроков."
            elif save_profile_settings(
                request.supabase_access_token,
                request.supabase_user.id,
                form["display_name"],
                form["level"],
                daily_goal,
                **({"daily_goal_minutes": int(minute_goal)} if "daily_goal_minutes" in request.POST else {}),
            ):
                return redirect(f"{reverse('home')}?welcome=1")
            else:
                error = "Не удалось сохранить настройки. Попробуй ещё раз."
    return render(
        request,
        "onboarding.html",
        {
            "onboarding_form": form,
            "onboarding_levels": PROFILE_LEVELS,
            "daily_goal_minutes_options": DAILY_GOAL_MINUTES,
            "onboarding_error": error,
        },
        status=400 if error else 200,
    )


_COURSE_SETTINGS_LIMITS = {
    "ru": "Дневная цель и напоминания сейчас работают только в польском курсе.",
    "pl": "Cel dzienny i przypomnienia działają obecnie tylko w kursie polskiego.",
    "en": "Daily goals and reminders currently work only in the Polish course.",
}

_ACCOUNT_NAME_UNAVAILABLE = {
    "ru": "Не удалось загрузить имя. Обнови страницу и попробуй ещё раз.",
    "pl": "Nie udało się wczytać imienia. Odśwież stronę i spróbuj ponownie.",
    "en": "Could not load your name. Refresh the page and try again.",
}


def _account_settings_context(request, name):
    language = (get_language() or "ru").split("-", 1)[0]
    return {
        "account_display_name": name,
        "account_name_result": request.GET.get("account_name", "") if request.method == "GET" else "",
        "course_settings_limit": _COURSE_SETTINGS_LIMITS.get(language, _COURSE_SETTINGS_LIMITS["ru"]),
        "account_name_unavailable": _ACCOUNT_NAME_UNAVAILABLE.get(language, _ACCOUNT_NAME_UNAVAILABLE["ru"]),
    }


@require_browser_user
@require_http_methods(["GET", "POST"])
def profile(request: HttpRequest, section: str = "profile") -> HttpResponse:
    web_course = study_mode.active_web_code(request)
    if request.method == "POST" and request.POST.get("form_action") == "account_name":
        name = request.POST.get("display_name", "").strip()
        if not name:
            result = "empty"
        elif len(name) > 80:
            result = "long"
        elif save_profile_display_name(request.supabase_access_token, request.supabase_user.id, name):
            result = "saved"
        else:
            result = "failed"
        target = reverse("profile") if section == "profile" else reverse("system-settings")
        return _no_store(redirect(f"{target}?account_name={result}#settings-account"))
    if section == "profile" and request.method == "GET" and web_course == "pl":
        old_next = _safe_profile_next(request)
        if old_next:
            return _no_store(redirect(f"{reverse('system-settings')}?{urlencode({'next': old_next})}#profile-course-level"))
    security_error = getattr(request, "_security_error", "")
    if web_course != "pl":
        from polskiflow.package_level import PACKAGE_COURSE_LEVELS, package_course_level, set_package_course_level
        from polskiflow.spanish_level import SPANISH_LEVELS, set_spanish_level_receipt, spanish_level_preference

        is_spanish = web_course == "es"
        is_package = web_course in {"it-pilot", "en"}
        if section == "profile" and (request.method == "GET" or security_error):
            if request.GET.get("spanish_level_saved") == "1" and web_course == "es":
                return _no_store(redirect(reverse("system-settings") + "?spanish_level_saved=1#spanish-level-setting"))
            display_name = load_profile_display_name(request.supabase_access_token, request.supabase_user.id)
            return _no_store(render(request, "profile.html", {
                **_account_settings_context(request, display_name),
                "profile_course_level": spanish_level_preference(request) if is_spanish else package_course_level(request, web_course) if is_package else "",
                "profile_display_name": display_name,
                "profile_email": request.supabase_user.email,
                "security_error": security_error,
            }))

        level = spanish_level_preference(request) if is_spanish else package_course_level(request, web_course) if is_package else ""
        error = ""
        status = 200
        if request.method == "POST":
            action = request.POST.get("form_action")
            if is_spanish and action == "spanish_level":
                level = request.POST.get("spanish_level")
                if level not in ("", *SPANISH_LEVELS):
                    error, status = "invalid", 400
                else:
                    try:
                        update_spanish_level(request.supabase_access_token, level)
                    except SupabaseAuthError:
                        error, status = "error", 503
                    else:
                        response = redirect(reverse("system-settings") + "?spanish_level_saved=1#spanish-level-setting")
                        set_spanish_level_receipt(response, request, level)
                        return _no_store(response)
            elif is_package and action == "package_level":
                level = request.POST.get("spanish_level", "")
                if level not in PACKAGE_COURSE_LEVELS:
                    error, status = "invalid", 400
                else:
                    response = redirect(reverse("system-settings") + "?spanish_level_saved=1#spanish-level-setting")
                    set_package_course_level(response, request, web_course, level)
                    return _no_store(response)
            else:
                return _no_store(HttpResponse(status=409))
        return _no_store(render(request, "settings.html", {
            **_account_settings_context(request, load_profile_display_name(
                request.supabase_access_token, request.supabase_user.id,
            )),
            "settings_course_level": level,
            "spanish_levels": SPANISH_LEVELS if is_spanish else PACKAGE_COURSE_LEVELS if is_package else (),
            "spanish_level": level,
            "level_allow_auto": is_spanish,
            "level_form_action": "spanish_level" if is_spanish else "package_level",
            "spanish_level_error": error,
            "spanish_level_saved": request.method == "GET" and request.GET.get("spanish_level_saved") == "1",
            "interface_language_override": request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME),
        }, status=status))
    form_action = request.POST.get("form_action") if request.method == "POST" else None
    if form_action == "spanish_level":
        return _no_store(HttpResponse(status=409))
    if section == "settings" and request.method == "POST":
        if form_action == "restore_practice_topics":
            response = redirect("system-settings")
            if not persist_practice_topics(response, request, exclude_remote_work=False):
                return _no_store(redirect(f"{reverse('system-settings')}?practice_sync_error=1#practice-topics-settings"))
            return _no_store(response)
        if form_action == "polish_exam_goal":
            value = request.POST.get("polish_exam_goal")
            if value not in {"on", "off"}:
                return _no_store(HttpResponse(status=400))
            try:
                update_polish_exam_goal(request.supabase_access_token, value == "on")
            except SupabaseAuthError:
                return _no_store(redirect(reverse("system-settings") + "?exam_goal_error=1#exam-preference"))
            return _no_store(redirect(reverse("system-settings") + "#exam-preference"))
        if form_action not in {"profile", "reminders"}:
            return HttpResponseNotAllowed(["GET", "POST"])
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    dashboard = load_dashboard_progress(
        request.supabase_access_token,
        request.supabase_user.id,
        fallback_name,
    )
    profile_form = {
        "display_name": dashboard.display_name,
        "level": dashboard.level,
        "daily_goal_lessons": dashboard.daily_goal_lessons,
        "daily_goal_minutes": str(dashboard.daily_goal_minutes),
    }
    profile_message = ""
    profile_error = ""
    excluded_topics = excluded_practice_topics(request)
    practice_sync_available = request._practice_preferences is not None
    practice_topics_error = (
        "Не удалось сохранить темы практики. Попробуй ещё раз."
        if request.GET.get("practice_sync_error") == "1" else ""
    )
    show_settings = section == "settings" or (request.method == "POST" and not security_error)
    reminder_preferences = (load_reminder_preferences(
        request.supabase_access_token,
        request.supabase_user.id,
    ) if show_settings else None)
    reminder_available = reminder_preferences is not None
    if reminder_preferences is None:
        reminder_preferences = {
            "daily_reminder_enabled": False,
            "reminder_time": "19:00",
            "timezone": "Europe/Warsaw",
        }
    reminder_message = ""
    reminder_error = ""
    return_next = _safe_profile_next(request) if show_settings else ""
    if not security_error and request.method == "POST" and form_action == "reminders":
        reminder_time = request.POST.get("reminder_time", "")
        try:
            datetime.strptime(reminder_time, "%H:%M")
        except ValueError:
            reminder_error = "Укажите корректное время напоминания"
        else:
            reminder_preferences = {
                "daily_reminder_enabled": request.POST.get("daily_reminder_enabled") == "on",
                "reminder_time": reminder_time,
                "timezone": "Europe/Warsaw",
            }
            if save_reminder_preferences(
                request.supabase_access_token,
                request.supabase_user.id,
                reminder_preferences["daily_reminder_enabled"],
                reminder_preferences["reminder_time"],
                reminder_preferences["timezone"],
            ):
                reminder_message = "Настройки напоминаний сохранены"
                reminder_available = True
            else:
                reminder_error = "Не удалось сохранить настройки напоминаний. Попробуйте ещё раз."
    elif not security_error and request.method == "POST" and (form_action == "profile" or section == "profile"):
        profile_form = {
            "display_name": request.POST.get("display_name", dashboard.display_name).strip(),
            "level": request.POST.get("level", dashboard.level).upper(),
            "daily_goal_lessons": request.POST.get("daily_goal_lessons", str(dashboard.daily_goal_lessons)),
            "daily_goal_minutes": request.POST.get("daily_goal_minutes", str(dashboard.daily_goal_minutes)),
        }
        if "display_name" in request.POST and not profile_form["display_name"]:
            profile_error = "Укажите имя"
        elif "display_name" in request.POST and len(profile_form["display_name"]) > 80:
            profile_error = "Имя должно быть не длиннее 80 символов"
        elif profile_form["level"] not in PROFILE_LEVELS:
            profile_error = "Выберите уровень от A1 до C2"
        elif "daily_goal_minutes" in request.POST and profile_form["daily_goal_minutes"] not in {str(value) for value in DAILY_GOAL_MINUTES}:
            profile_error = "Выбери цель 10, 15 или 30 минут."
        elif not profile_form["daily_goal_lessons"].isdigit() or not 1 <= int(profile_form["daily_goal_lessons"]) <= 10:
            profile_error = "Цель должна быть от 1 до 10 уроков в день"
        elif save_profile_settings(
            request.supabase_access_token,
            request.supabase_user.id,
            profile_form["display_name"] if "display_name" in request.POST else None,
            profile_form["level"],
            int(profile_form["daily_goal_lessons"]),
            **({"daily_goal_minutes": int(profile_form["daily_goal_minutes"])} if "daily_goal_minutes" in request.POST else {}),
        ):
            dashboard = replace(
                dashboard,
                display_name=profile_form["display_name"],
                level=profile_form["level"],
                daily_goal_lessons=legacy_lessons_from_minutes(int(profile_form["daily_goal_minutes"])) if "daily_goal_minutes" in request.POST else int(profile_form["daily_goal_lessons"]),
                daily_goal_minutes=int(profile_form["daily_goal_minutes"]) if "daily_goal_minutes" in request.POST else minutes_from_legacy_lessons(int(profile_form["daily_goal_lessons"])),
            )
            profile_message = "Профиль сохранён"
            if request.POST.get('practice_topics_present') == '1':
                if practice_sync_available and save_practice_preferences(
                    request.supabase_access_token, request.supabase_user.id,
                    request.POST.get('exclude_remote_work') == 'on',
                ):
                    practice_sync_available = True
                else:
                    profile_message = ''
                    profile_error = 'Профиль сохранён, но темы практики не синхронизированы. Попробуй ещё раз.'
        else:
            profile_error = "Не удалось сохранить профиль. Попробуйте ещё раз."
    if profile_message and not profile_error and return_next:
        response = _no_store(redirect(return_next))
        if request.POST.get("practice_topics_present") == "1":
            set_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on")
        return _no_store(response)
    response = render(
        request,
        "settings.html" if show_settings else "profile.html",
        {
            "dashboard": dashboard,
            "email": request.supabase_user.email or "Email не указан",
            "profile_display_name": dashboard.display_name,
            "profile_email": request.supabase_user.email,
            "profile_course_level": dashboard.level,
            "profile_levels": PROFILE_LEVELS,
            "daily_goal_minutes_options": DAILY_GOAL_MINUTES,
            "profile_form": profile_form,
            "return_next": return_next,
            "exclude_remote_work": request.POST.get("exclude_remote_work") == "on" if request.method == "POST" and request.POST.get("practice_topics_present") == "1" and request.POST.get("form_action") != "reminders" else "remote-work" in excluded_topics,
            "practice_sync_available": practice_sync_available,
            "profile_message": profile_message,
            "profile_error": profile_error,
            "security_error": security_error,
            "practice_topics_error": practice_topics_error,
            **_account_settings_context(request, dashboard.display_name if dashboard.available else None),
            "settings_course_level": profile_form["level"],
            "polish_exam_goal": request.supabase_user.polish_exam_goal,
            "polish_exam_goal_error": request.GET.get("exam_goal_error") == "1",
            "reminder_preferences": reminder_preferences,
            "reminder_available": reminder_available,
            "reminder_message": reminder_message,
            "reminder_error": reminder_error,
            "interface_language_override": request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME),
        },
    )
    if profile_message and request.POST.get("practice_topics_present") == "1":
        set_practice_topics(response, request, exclude_remote_work=request.POST.get("exclude_remote_work") == "on")
    return _no_store(response)


def sources(request: HttpRequest) -> HttpResponse:
    """Show the public attribution and content-source policy summary."""
    return render(request, "sources.html")


def privacy(request: HttpRequest) -> HttpResponse:
    """Show a public, factual inventory of current data handling."""
    # Language and account controls both depend on cookies, including for guests.
    response = _no_store(render(request, "privacy.html"))
    patch_vary_headers(response, ["Cookie"])
    return response


@require_browser_user
def profile_data_export(request: HttpRequest) -> HttpResponse:
    """Download an owner-scoped, token-free learning-data snapshot."""
    export = load_privacy_export(
        request.supabase_access_token, request.supabase_user.id, include_legacy_reviews=True,
    )
    if not export.available:
        response = JsonResponse({"error": gettext("Данные временно недоступны. Попробуйте экспорт позже.")}, status=503)
    else:
        response = JsonResponse({
            "schema_version": "2.3",
            "exported_at": timezone.now().isoformat(),
            "account": {"email": request.supabase_user.email},
            **export.datasets,
        }, json_dumps_params={"ensure_ascii": False, "indent": 2})
        response["Content-Disposition"] = 'attachment; filename="lingoflow-data.json"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _practice_level_resolution(request, available_levels, fallback):
    """Return (resolved_available_level, requested_or_profile_level)."""
    level = request.GET.get("level", "").upper()
    if level not in PROFILE_LEVELS:
        saved = load_profile_level(request.supabase_access_token, request.supabase_user.id)
        level = saved.upper() if saved else fallback
    if level not in PROFILE_LEVELS:
        return fallback, fallback
    resolved = next(
        (candidate for candidate in reversed(PROFILE_LEVELS[:PROFILE_LEVELS.index(level) + 1])
         if candidate in available_levels),
        next(iter(available_levels)),
    )
    return resolved, level


def _practice_level(request, available_levels, fallback):
    """Keep specific older links usable while using the profile for normal entry."""
    return _practice_level_resolution(request, available_levels, fallback)[0]


@require_browser_user
def writing_practice(request: HttpRequest) -> HttpResponse:
    """Browser-local writing practice with optional, explicit AI feedback."""
    from polskiflow.ai_writing import assignment_token, practice_assignment, writing_ai_available
    selected_level, source_level = _practice_level_resolution(request, WRITING_PROMPTS, "B1")
    return _no_store(render(
        request,
        "writing.html",
        {
            "writing_prompts": tuple({**prompt, "ai_token": assignment_token(request.supabase_user.id, practice_assignment(prompt, selected_level))} for prompt in enrich_writing_prompts(WRITING_PROMPTS[selected_level])),
            "writing_ai_available": writing_ai_available(),
            "selected_writing_level": selected_level,
            "c1_c2_fallback_level": source_level if source_level in {"C1", "C2"} and selected_level == "B2" else "",
        },
    ))


@require_browser_user
@require_http_methods(["GET", "POST"])
def listening_practice(request: HttpRequest) -> HttpResponse:
    """Listening practice with an owner-scoped B2 result and follow-up."""
    b2_state = request.POST.get('b2_attempt') or attempt_state(request.supabase_user.id)
    b2_saved = None
    b2_result = None
    b2_error = False
    if request.method == 'POST' and (request.POST.get('active_section') == 'b2-listening' or any(question['id'] in request.POST for question in LISTENING_B2['questions'])):
        if request.POST.get('b2_attempt'):
            try:
                b2_result = grade_b2_listening(request.supabase_user.id, b2_state, request.POST, LISTENING_B2['questions'])
            except (signing.BadSignature, ValueError, TypeError, KeyError):
                return HttpResponse('Invalid listening attempt', status=400)
            b2_saved = save_listening_result(request.supabase_access_token, request.supabase_user.id, b2_result)
            if b2_saved:
                return _no_store(redirect('/listening/?result=' + b2_result['attempt_id'] + '#b2-listening'))
        b2_error = True
    elif request.GET.get('result'):
        rows = load_listening_results(request.supabase_access_token, request.supabase_user.id, request.GET['result'])
        if rows:
            b2_result, b2_saved = rows[0], True
        else:
            b2_error = True
    b2_followup = b2_listening_followup(b2_result) if b2_saved else None
    submitted = request.method == "POST"
    answers = {item["id"]: request.POST.get(item["id"], "") for item in LISTENING_ITEMS}
    display_items = tuple(
        {
            **item,
            "selected": answers[item["id"]],
            "is_correct": submitted and answers[item["id"]] == item["answer"],
        }
        for item in LISTENING_ITEMS
    )
    score = sum(item["is_correct"] for item in display_items) if submitted else None
    dialogue_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_DIALOGUE["questions"]
    }
    dialogue_questions = tuple(
        {
            **question,
            "selected": dialogue_answers[question["id"]],
            "is_correct": submitted
            and dialogue_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_DIALOGUE["questions"]
    )
    dialogue_submitted = submitted and any(dialogue_answers.values())
    dialogue_score = (
        sum(question["is_correct"] for question in dialogue_questions)
        if dialogue_submitted
        else None
    )
    from polskiflow.audio_cdn import audio_static_url
    from polskiflow.domain.practice_listening_media import manifest, practice_media

    def media_urls(name, content):
        paths = practice_media(name, content["lines"])
        return {
            part: audio_static_url(path, version=manifest()[f"{name}-{part}"]["sha256"][:12])
            for part, path in paths.items()
        } if paths else {}

    dialogue = {**LISTENING_DIALOGUE, "questions": dialogue_questions, "media": media_urls("dialogue", LISTENING_DIALOGUE)}
    b1_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_B1["questions"]
    }
    b1_questions = tuple(
        {
            **question,
            "selected": b1_answers[question["id"]],
            "is_correct": submitted
            and b1_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_B1["questions"]
    )
    b1_submitted = submitted and any(b1_answers.values())
    b1_listening = {**LISTENING_B1, "questions": b1_questions, "media": media_urls("b1", LISTENING_B1)}
    b2_answers = {
        question["id"]: request.POST.get(question["id"], "")
        for question in LISTENING_B2["questions"]
    }
    b2_questions = tuple(
        {
            **question,
            "selected": b2_answers[question["id"]],
            "is_correct": submitted
            and b2_answers[question["id"]] == question["answer"],
        }
        for question in LISTENING_B2["questions"]
    )
    b2_submitted = (submitted and any(b2_answers.values())) or b2_saved is True
    if b2_saved:
        b2_questions = tuple({**question, 'is_correct': not bool(b2_result['missed_mask'] & (1 << index))}
                             for index, question in enumerate(b2_questions))
    b2_listening = {**LISTENING_B2, "questions": b2_questions, "media": media_urls("b2", LISTENING_B2)}
    from polskiflow.domain.native_listening import LISTENING_C1, LISTENING_C2

    c1_answers = {q["id"]: request.POST.get(q["id"], "") for q in LISTENING_C1["questions"]}
    c1_questions = tuple(
        {**q, "selected": c1_answers[q["id"]], "is_correct": submitted and c1_answers[q["id"]] == q["answer"]}
        for q in LISTENING_C1["questions"]
    )
    c1_submitted = submitted and any(c1_answers.values())
    c1_listening = {
        **LISTENING_C1,
        "questions": c1_questions,
        "media": media_urls("c1-energy-transition-debate", LISTENING_C1),
    }

    c2_answers = {q["id"]: request.POST.get(q["id"], "") for q in LISTENING_C2["questions"]}
    c2_questions = tuple(
        {**q, "selected": c2_answers[q["id"]], "is_correct": submitted and c2_answers[q["id"]] == q["answer"]}
        for q in LISTENING_C2["questions"]
    )
    c2_submitted = submitted and any(c2_answers.values())
    c2_listening = {
        **LISTENING_C2,
        "questions": c2_questions,
        "media": media_urls("c2-editorial-ethics-panel", LISTENING_C2),
    }

    word_submitted = submitted and any(answers.values())
    active_section = request.POST.get("active_section", "")
    listening_sections = {
        "A1": "a1-a2-listening", "A2": "a1-a2-listening",
        "B1": "b1-listening", "B2": "b2-listening",
        "C1": "c1-listening", "C2": "c2-listening",
    }
    c1_c2_fallback_level = ""
    if active_section not in {*listening_sections.values(), "listening-words"}:
        if c2_submitted:
            active_section = "c2-listening"
        elif c1_submitted:
            active_section = "c1-listening"
        elif b2_submitted or request.GET.get("result"):
            active_section = "b2-listening"
        elif b1_submitted:
            active_section = "b1-listening"
        elif word_submitted:
            active_section = "listening-words"
        elif submitted:
            active_section = "a1-a2-listening"
        else:
            resolved_level, _source_level = _practice_level_resolution(request, listening_sections, "A1")
            active_section = listening_sections[resolved_level]
    response = render(
        request,
        "listening.html",
        {
            "listening_items": display_items,
            "score": score,
            "submitted": word_submitted,
            "listening_active_section": active_section,
            "c1_c2_fallback_level": c1_c2_fallback_level,
            "dialogue": dialogue,
            "c1_listening": c1_listening,
            "c1_submitted": c1_submitted,
            "c2_listening": c2_listening,
            "c2_submitted": c2_submitted,
            "dialogue_submitted": dialogue_submitted,
            "dialogue_score": dialogue_score,
            "b1_listening": b1_listening,
            "b1_submitted": b1_submitted,
            "b1_score": sum(question["is_correct"] for question in b1_questions)
            if b1_submitted
            else None,
            "b2_state": b2_state, "b2_saved": b2_saved, "b2_error": b2_error,
            "b2_followup": b2_followup,
            "b2_listening": b2_listening,
            "b2_submitted": b2_submitted,
            "b2_score": sum(question["is_correct"] for question in b2_questions)
            if b2_submitted
            else None,
        },
    )

    return _no_store(response)


def _build_daily_plan_result(request: HttpRequest, catalog, dashboard, personal_words):
    try:
        plan_minutes = int(request.GET.get("minutes", "15"))
    except (TypeError, ValueError):
        plan_minutes = 15
    if plan_minutes not in DAILY_TIME_MODES:
        plan_minutes = 15
    effective_minutes = plan_minutes if "minutes" in request.GET else dashboard.daily_goal_minutes
    lesson_tasks = build_daily_plan(
        catalog,
        level=dashboard.level,
        completed_all_time=dashboard.all_completed_lesson_ids,
        completed_today=dashboard.completed_lesson_ids,
        personal_words=personal_words,
        today=timezone.localdate(),
        daily_task_limit=dashboard.daily_goal_lessons,
        recent_completion_results=dashboard.recent_completion_results,
        time_budget_minutes=effective_minutes,
    )
    completed_count = sum(task["completed"] for task in lesson_tasks)
    progress_percent = daily_plan_progress(lesson_tasks)["progress_percent"]
    due_words = count_due_words(personal_words, timezone.localdate()) if personal_words is not None else None
    return dashboard, lesson_tasks, completed_count, progress_percent, effective_minutes, due_words


def _daily_plan(request: HttpRequest, catalog):
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, personal_words = parallel_reads(
        partial(load_dashboard_progress, token, owner, fallback_name),
        partial(load_personal_words, token, owner),
    )
    return _build_daily_plan_result(request, catalog, dashboard, personal_words)


def _no_store(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "private, no-store"
    return response


def _auth_rate_limit_response(request, context, template, retry_after):
    context["error"] = "Слишком много попыток. Подождите и попробуйте снова."
    response = render(request, template, context, status=429)
    response["Retry-After"] = str(retry_after)
    return _no_store(response)


@require_browser_user
def course(request: HttpRequest) -> HttpResponse:
    fallback_name = (request.supabase_user.email or "ученик").split("@", 1)[0]
    token, owner = request.supabase_access_token, request.supabase_user.id
    dashboard, lesson_bookmarks = parallel_reads(
        partial(load_dashboard_progress, token, owner, fallback_name),
        partial(load_lesson_bookmarks, token, owner),
    )
    selected_level = select_cefr_level(request, dashboard.level)
    all_topics = course_topics()

    def count_label(count: int, forms: tuple[str, str, str]) -> str:
        if count % 10 == 1 and count % 100 != 11:
            suffix = forms[0]
        elif count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
            suffix = forms[1]
        else:
            suffix = forms[2]
        return f"{count} {suffix}"
    level_topics = [topic for topic in all_topics if topic["level"] == selected_level]
    from polskiflow.unit_checkpoints import checkpoint_links, course_units

    units = course_units("pl", selected_level, topics=level_topics)
    checkpoints = checkpoint_links(request, "pl", selected_level, units)
    for position, topic in enumerate(level_topics, 1):
        topic["course_position"] = position
        pilot = journey(topic['id'], get_language())
        topic['journey'] = pilot if pilot and set(pilot['lessons']) <= {item['id'] for item in topic['lessons']} else None
        completed_count = 0
        next_lesson = None
        for lesson in topic["lessons"]:
            lesson["completed"] = lesson["id"] in dashboard.all_completed_lesson_ids
            lesson["saved"] = lesson["id"] in (lesson_bookmarks or set())
            if lesson["completed"]:
                completed_count += 1
            elif next_lesson is None:
                next_lesson = lesson
        lesson_count = len(topic["lessons"])
        topic["completed_count"] = completed_count
        topic["lesson_count"] = lesson_count
        topic["progress_percent"] = round(completed_count / lesson_count * 100)
        topic["next_lesson"] = next_lesson
        topic["completed"] = completed_count == lesson_count
    filters = {
        "q": request.GET.get("q", "").strip()[:120],
        "topic": request.GET.get("topic", ""),
        "kind": request.GET.get("kind", ""),
        "duration": request.GET.get("duration", ""),
        "completion": request.GET.get("completion", ""),
    }
    valid_topic_ids = {topic["id"] for topic in level_topics}
    if filters["topic"] not in valid_topic_ids:
        filters["topic"] = ""
    if filters["kind"] not in LESSON_KINDS:
        filters["kind"] = ""
    if filters["duration"] not in DURATION_FILTERS:
        filters["duration"] = ""
    if filters["completion"] not in COMPLETION_FILTERS:
        filters["completion"] = ""
    topics = filter_course_topics(
        level_topics,
        query=filters["q"],
        topic_id=filters["topic"],
        kind=filters["kind"],
        duration=filters["duration"],
        completion=filters["completion"],
        localize=gettext,
    )
    default_topic = next(
        (topic for topic in topics if not topic["completed"]),
        topics[0] if topics else None,
    )
    requested_topic_id = request.GET.get("show")
    active_topic = next(
        (topic for topic in topics if topic["id"] == requested_topic_id),
        default_topic,
    )
    active_topic_id = active_topic["id"] if active_topic else ""
    active_filters = {key: value for key, value in filters.items() if value}
    course_path = reverse("course")
    course_topic_index = [
        {
            "id": topic["id"],
            "title": topic["title"],
            "href": f'{course_path}?{urlencode({**active_filters, "level": selected_level, "show": topic["id"]})}#topic-{topic["id"]}',
        }
        for topic in topics
    ]
    catalog_filter_count = len(active_filters)
    catalog_filters_active = bool(active_filters)
    course_resume = (
        {"lesson": active_topic["next_lesson"], "topic": active_topic["title"]}
        if dashboard.available and not catalog_filters_active and active_topic and active_topic["next_lesson"]
        else None
    )
    result_lesson_count = sum(len(topic["lessons"]) for topic in topics)
    return render(
        request,
        "course.html",
        {
            "dashboard": dashboard,
            "course_topics": [active_topic] if active_topic else [],
            "course_topic_index": course_topic_index,
            "course_checkpoints": checkpoints if not catalog_filters_active else [],
            "active_topic_id": active_topic_id,
            "course_resume": course_resume,
            "catalog_filters_active": catalog_filters_active,
            "catalog_filter_count": catalog_filter_count,
            "selected_level": selected_level,
            "diagnostic_level_applied": request.GET.get("diagnostic") == "applied",
            "catalog_filters": filters,
            "catalog_topic_options": level_topics,
            "catalog_kind_options": LESSON_KINDS.items(),
            "catalog_result_topic_label": count_label(
                len(topics), ("тема", "темы", "тем")
            ),
            "catalog_result_lesson_label": count_label(
                result_lesson_count, ("урок", "урока", "уроков")
            ),
            "lesson_bookmarks_available": lesson_bookmarks is not None,
        },
    )


def _safe_next(request: HttpRequest) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or "/"
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return "/"


def _safe_profile_next(request: HttpRequest) -> str:
    candidate = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if not candidate or not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return ""
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return ""
