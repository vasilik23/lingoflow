"""Public introduction and session-free, read-only course mini-lessons."""
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.views.i18n import set_language

from polskiflow.content import lesson_navigation
from polskiflow.domain.lesson_feedback_hint import feedback_hint
from polskiflow.italian_pilot import italian_public_entry_enabled, italian_web_selected
from polskiflow.domain.public_demo import DEMO_SALT, checked_answer, demo_version
from polskiflow.public_demo_store import DEMO_LESSONS, load_demo_lesson
from polskiflow.public_mission import meeting_mission, meeting_mission_copy
from polskiflow.public_trial_next import trial_next
from polskiflow.spanish_lessons import interface_language

COURSE_INTRO = {
    "ru": {
        "heading": "Польский и испанский для реальных ситуаций",
        "hint": "Выбери язык и попробуй урок без регистрации.",
        "pl": "Польский", "es": "Испанский",
        "pl_trial": "Попробовать польский · A1", "es_trial": "Попробовать испанский · A1",
        "pl_body": "Начни с основ или потренируй польский для жизни в Польше.",
        "es_body": "Послушай диалог и потренируй фразы для повседневных ситуаций.",
        "it": "Итальянский", "it_body": "Начни с коротких текстов, аудирования и диалогов.",
        "steps": "На регистрации выбери язык обучения. Позже его можно сменить в настройках.",
        "sample": "Польский · A2",
    },
    "pl": {
        "heading": "Polski i hiszpański w codziennych sytuacjach",
        "hint": "Wybierz język i wypróbuj lekcję bez rejestracji.",
        "pl": "Polski", "es": "Hiszpański",
        "pl_trial": "Wypróbuj polski · A1", "es_trial": "Wypróbuj hiszpański · A1",
        "pl_body": "Zacznij od podstaw lub poćwicz polski przydatny w życiu w Polsce.",
        "es_body": "Posłuchaj dialogu i przećwicz zwroty przydatne na co dzień.",
        "it": "Włoski", "it_body": "Zacznij od krótkich tekstów, nagrań i dialogów.",
        "steps": "Wybierz język nauki podczas rejestracji. Później możesz go zmienić w ustawieniach.",
        "sample": "Polski · A2",
    },
    "en": {
        "heading": "Polish and Spanish for real-life situations",
        "hint": "Choose a language and try a lesson without signing up.",
        "pl": "Polish", "es": "Spanish",
        "pl_trial": "Try Polish · A1", "es_trial": "Try Spanish · A1",
        "pl_body": "Start with the basics or practise Polish for everyday life in Poland.",
        "es_body": "Listen to a dialogue and practise phrases for everyday situations.",
        "it": "Italian", "it_body": "Start with short readings, listening exercises and dialogues.",
        "steps": "Choose a study language when you sign up. You can change it later in Settings.",
        "sample": "Polish · A2",
    },
}

INTRO_MINI_QUIZ = {
    "ru": {
        "eyebrow": "Быстрая проверка · A1",
        "title": "Попробуй один вопрос прямо сейчас",
        "prompt": "Вы в кофейне в Варшаве. Как вежливо заказать кофе с молоком?",
        "options": (
            ("Poproszę kawę z mlekiem.", True),
            ("Daj mi kawę teraz.", False),
            ("Mam na imię kawa.", False),
        ),
        "correct_feedback": "Верно! «Poproszę…» — естественная и вежливая форма заказа в польском.",
        "wrong_feedback": "Почти! Для вежливого заказа используется «Poproszę kawę z mlekiem.»",
        "cta": "Продолжить в полном пробном уроке",
    },
    "pl": {
        "eyebrow": "Szybkie sprawdzenie · A1",
        "title": "Wypróbuj jedno pytanie od razu",
        "prompt": "Jesteś w kawiarni w Warszawie. Jak uprzejmie zamówić kawę z mlekiem?",
        "options": (
            ("Poproszę kawę z mlekiem.", True),
            ("Daj mi kawę teraz.", False),
            ("Mam na imię kawa.", False),
        ),
        "correct_feedback": "Dobrze! «Poproszę…» to naturalny i uprzejmy sposób zamawiania.",
        "wrong_feedback": "Prawie! Do uprzejmego zamówienia użyj zwrotu «Poproszę kawę z mlekiem.»",
        "cta": "Kontynuuj w pełnej lekcji próbnej",
    },
    "en": {
        "eyebrow": "Quick check · A1",
        "title": "Try one question right now",
        "prompt": "You're at a café in Warsaw. How do you politely order a coffee with milk?",
        "options": (
            ("Poproszę kawę z mlekiem.", True),
            ("Daj mi kawę teraz.", False),
            ("Mam na imię kawa.", False),
        ),
        "correct_feedback": "Correct! «Poproszę…» is the natural, polite way to order in Polish.",
        "wrong_feedback": "Almost! The polite way to order is «Poproszę kawę z mlekiem.»",
        "cta": "Continue in the full trial lesson",
    },
}


def _private(response):
    response['Cache-Control'] = 'private, no-store'
    return response


_DEMO_LANG_LABELS = {
    "ru": {"pl": "Польский", "es": "Испанский", "it": "Итальянский"},
    "pl": {"pl": "Polski", "es": "Hiszpański", "it": "Włoski"},
    "en": {"pl": "Polish", "es": "Spanish", "it": "Italian"},
}


def demo_nav_items(active_code):
    locale = interface_language()
    labels = _DEMO_LANG_LABELS.get(locale, _DEMO_LANG_LABELS["ru"])
    items = [{"code": "pl", "label": labels["pl"], "url": reverse("public-demo"), "active": active_code == "pl"}]
    if settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        items.append({"code": "es", "label": labels["es"], "url": reverse("spanish-guest-demo"), "active": active_code == "es"})
    if italian_public_entry_enabled():
        items.append({"code": "it", "label": labels["it"], "url": reverse("italian-guest-demo"), "active": active_code == "it"})
    return items


def set_interface_language(request):
    response = set_language(request)
    if request.method == 'POST' and request.POST.get('language') == 'system':
        response.delete_cookie(
            settings.LANGUAGE_COOKIE_NAME,
            path=settings.LANGUAGE_COOKIE_PATH,
            domain=settings.LANGUAGE_COOKIE_DOMAIN,
            samesite=settings.LANGUAGE_COOKIE_SAMESITE,
        )
    return response


@require_http_methods(['GET', 'HEAD'])
def public_about(request):
    copy = COURSE_INTRO[interface_language()]
    levels = {"pl": "A1–C2"}
    if settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        levels["es"] = "A1–B2"
    if settings.ITALIAN_PILOT_OPEN_TO_LEARNERS:
        levels["it"] = "A1"
    courses = [
        {"name": copy[code], "level": level, "description": copy[f"{code}_body"]}
        for code, level in levels.items()
    ]
    return _private(render(request, 'public_about.html', {"courses": courses}))


@require_http_methods(['GET', 'HEAD'])
def public_intro(request):
    spanish_open = settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
    italian_open = italian_public_entry_enabled()
    course_intro = None
    if spanish_open or italian_open:
        locale = interface_language()
        copy = COURSE_INTRO[locale]
        courses = [("pl", "A1–C2", "public-demo")]
        if spanish_open:
            courses.append(("es", "A1–B2", "spanish-guest-demo"))
        if italian_open:
            pilot_level = {"ru": "A1 · ранний доступ", "pl": "A1 · wczesny dostęp", "en": "A1 · early access"}[locale]
            courses.append(("it", pilot_level, "italian-guest-demo"))
        italian_action = {"ru": "Попробовать итальянский · A1", "pl": "Wypróbuj włoski · A1",
                          "en": "Try Italian · A1"}[locale]
        heading = {"ru": "Языки для реальных ситуаций", "pl": "Języki w codziennych sytuacjach",
                   "en": "Languages for real-life situations"}[locale] if italian_open else copy["heading"]
        course_intro = {
            **copy, "heading": heading,
            "courses": [
                {"code": code, "name": copy[code], "level": level, "route": route,
                 "description": copy[f"{code}_body"], "action": italian_action if code == "it" else copy[f"{code}_trial"]}
                for code, level, route in courses
            ],
        }
    return _private(render(request, 'public_intro.html', {
        'course_intro': course_intro,
    }))


_ITALIAN_DEMO_COPY = {
    "ru": ("В итальянском кафе", "Как вежливо заказать кофе?", "Верно! Un caffè, per favore — «Один кофе, пожалуйста».",
           "Не совсем. Попробуй найти фразу, в которой есть и кофе, и «пожалуйста».",
           "Короткий мини-урок без регистрации. Ответы не сохраняются в прогресс."),
    "pl": ("We włoskiej kawiarni", "Jak uprzejmie zamówić kawę?", "Dobrze! Un caffè, per favore to „Poproszę kawę”.",
           "Niezupełnie. Poszukaj zdania, w którym jest i kawa, i prośba.",
           "Krótka lekcja próbna bez rejestracji. Odpowiedzi nie zapisują się w postępie."),
    "en": ("At an Italian café", "How do you politely order a coffee?",
           "Correct! Un caffè, per favore means “A coffee, please”.",
           "Not quite. Look for the phrase that says both “coffee” and “please”.",
           "Short trial lesson without signing up. Answers are not saved to progress."),
}


@require_http_methods(["GET", "HEAD", "POST"])
def italian_guest_demo(request):
    if not italian_public_entry_enabled():
        raise Http404
    title, prompt, correct, retry, note = _ITALIAN_DEMO_COPY[interface_language()]
    choices = (("thanks", "Grazie, arrivederci."), ("coffee", "Un caffè, per favore."),
               ("location", "Dov’è la stazione?"))
    answer = request.POST.get("answer", "")
    finished = request.method == "POST" and answer == "coffee"
    feedback = correct if finished else retry if request.method == "POST" else ""
    start = reverse("study-language-preferences") + "?start=italian"
    if italian_web_selected(request):
        start = reverse("home")
    return _private(render(request, "italian_guest_demo.html", {
        "title": title, "prompt": prompt, "note": note, "choices": choices,
        "finished": finished, "feedback": feedback, "selected_answer": answer, "start": start,
        "demo_nav": demo_nav_items("it"),
        "trial_next": trial_next(interface_language(), "it") if finished and not request.supabase_user else None,
    }))


@require_http_methods(['GET', 'HEAD', 'POST'])
def public_demo(request):
    if request.GET.get("mission") == "meeting":
        return _private(meeting_mission(request))
    level = request.GET.get('level', 'A1')
    if level not in DEMO_LESSONS:
        level = 'A1'
    lesson = load_demo_lesson(level)
    context = {'lesson': lesson, 'level': level, 'levels': tuple(DEMO_LESSONS),
               'demo_nav': demo_nav_items("pl"), 'unavailable': not lesson}
    status = 200 if lesson else 503
    if lesson:
        step = 'exercise' if request.GET.get('step') == 'exercise' else 'theory'
        context['state'] = signing.dumps({'version': demo_version(lesson)}, salt=DEMO_SALT)
        try:
            if request.method == 'POST':
                states, answers = request.POST.getlist('state'), request.POST.getlist('answer')
                if len(states) != 1 or len(answers) != 1:
                    raise ValueError('Missing or repeated fields')
                state = signing.loads(states[0], salt=DEMO_SALT, max_age=1800)
                if state != {'version': demo_version(lesson)} or answers[0] not in [str(i) for i in range(len(lesson['question']['options']))]:
                    raise ValueError('Changed lesson or invalid answer')
                review = signing.dumps({'version': demo_version(lesson), 'answer': int(answers[0])}, salt=DEMO_SALT)
                return _private(redirect(reverse('public-demo') + '?' + urlencode({'level': level, 'review': review})))
            reviews = request.GET.getlist('review')
            if reviews:
                if len(reviews) != 1:
                    raise ValueError('Repeated review')
                result = checked_answer(lesson, signing.loads(reviews[0], salt=DEMO_SALT, max_age=1800))
                context.update(result, feedback_hint=feedback_hint(lesson['id'], 0, lesson['question']))
                step = 'result'
        except (signing.BadSignature, ValueError, TypeError):
            context['demo_error'] = 'Не удалось проверить ответ. Попробуй ещё раз.'
            step, status = 'exercise', 400
        if step == 'result':
            next_lesson = (lesson_navigation(lesson['id']) or {}).get('next_lesson') if context['correct'] else None
            context['next_material'] = next_lesson or {**lesson, 'title': lesson['theory_title']}
            locale = interface_language()
            if locale == "en" and context["next_material"]["title"] == "Фразы знакомства":
                context["next_material_title_en"] = "Phrases for introducing yourself"
            if not request.supabase_user:
                context["trial_next"] = trial_next(locale, level)
        context['step'] = step
    return _private(render(request, 'public_demo.html', context, status=status))
