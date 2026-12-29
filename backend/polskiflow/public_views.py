"""Public introduction and session-free, read-only course mini-lessons."""
from urllib.parse import urlencode
from xml.sax.saxutils import escape

from django.conf import settings
from django.core import signing
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from django.views.i18n import set_language

from polskiflow.content import lesson_navigation
from polskiflow.domain.lesson_feedback_hint import feedback_hint
from polskiflow.english_course import english_course_enabled
from polskiflow.italian_pilot import italian_public_entry_enabled, italian_web_selected
from polskiflow.domain.public_demo import DEMO_SALT, checked_answer, demo_version
from polskiflow.public_demo_store import DEMO_LESSONS, load_demo_lesson
from polskiflow.public_mission import meeting_mission, meeting_mission_copy
from polskiflow.public_trial_next import trial_next
from polskiflow.spanish_lessons import interface_language


def _private(response):
    response['Cache-Control'] = 'private, no-store'
    return response


_DEMO_LANG_LABELS = {
    "ru": {"pl": "Польский", "es": "Испанский", "it": "Итальянский", "en": "Английский"},
    "pl": {"pl": "Polski", "es": "Hiszpański", "it": "Włoski", "en": "Angielski"},
    "en": {"pl": "Polish", "es": "Spanish", "it": "Italian", "en": "English"},
}


def demo_nav_items(active_code):
    locale = interface_language()
    labels = _DEMO_LANG_LABELS.get(locale, _DEMO_LANG_LABELS["ru"])
    items = [{"code": "pl", "label": labels["pl"], "url": reverse("public-demo"), "active": active_code == "pl"}]
    if english_course_enabled():
        items.append({"code": "en", "label": labels["en"], "url": reverse("english-guest-demo"), "active": active_code == "en"})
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
    return _private(redirect("login"))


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


_ENGLISH_DEMO_COPY = {
    "ru": ("В кофейне на английском", "Как вежливо заказать кофе с собой?",
           "Верно! Could I get a flat white to go, please? — естественная вежливая просьба в кофейне.",
           "Не совсем. Попробуй найти вежливую просьбу с «Could I get…» и «to go».",
           "Короткий мини-урок без регистрации. Ответы не сохраняются в прогресс."),
    "pl": ("W kawiarni po angielsku", "Jak uprzejmie zamówić kawę na wynos?",
           "Dobrze! Could I get a flat white to go, please? to naturalne i uprzejme zamówienie.",
           "Niezupełnie. Poszukaj uprzejmej prośby z „Could I get…” i „to go”.",
           "Krótka lekcja próbna bez rejestracji. Odpowiedzi nie zapisują się w postępie."),
    "en": ("At an English café", "How do you politely order a coffee to go?",
           "Correct! “Could I get a flat white to go, please?” is natural and polite.",
           "Not quite. Look for the polite request using “Could I get…” and “to go”.",
           "Short trial lesson without signing up. Answers are not saved to progress."),
}


def _simple_guest_demo(request, *, enabled, copy_map, choices, correct_key, course_code, course_badge, register_course, lang_attr, demo_url_name, start_url, start_label="", return_url=""):
    if not enabled:
        raise Http404
    title, prompt, correct, retry, note = copy_map[interface_language()]
    answer = request.POST.get("answer", "")
    finished = request.method == "POST" and answer == correct_key
    feedback = correct if finished else retry if request.method == "POST" else ""
    return _private(render(request, "italian_guest_demo.html", {
        "title": title, "prompt": prompt, "note": note, "choices": choices,
        "finished": finished, "feedback": feedback, "selected_answer": answer, "start": start_url,
        "start_label": start_label,
        "return_url": return_url,
        "demo_nav": demo_nav_items(course_code),
        "course_badge": course_badge,
        "register_course": register_course,
        "lang_attr": lang_attr,
        "demo_url_name": demo_url_name,
        "trial_next": trial_next(interface_language(), course_code) if finished and not request.supabase_user else None,
    }))


@require_http_methods(["GET", "HEAD", "POST"])
def italian_guest_demo(request):
    on_course = italian_web_selected(request)
    start = reverse("home") if on_course else reverse("study-language-preferences") + "?start=italian"
    return _simple_guest_demo(
        request,
        enabled=italian_public_entry_enabled(),
        copy_map=_ITALIAN_DEMO_COPY,
        choices=(("thanks", "Grazie, arrivederci."), ("coffee", "Un caffè, per favore."), ("location", "Dov’è la stazione?")),
        correct_key="coffee",
        course_code="it",
        course_badge="IT",
        register_course="it-pilot",
        lang_attr="it",
        demo_url_name="italian-guest-demo",
        start_url=start,
        start_label="" if on_course else "Начать итальянский · A1",
        return_url="" if on_course else reverse("home"),
    )


@require_http_methods(["GET", "HEAD", "POST"])
def english_guest_demo(request):
    from polskiflow.study_mode import active_web_code

    on_course = bool(request.supabase_user and active_web_code(request) == "en")
    start = reverse("home") if on_course else reverse("study-language-preferences") + "?start=english"
    return _simple_guest_demo(
        request,
        enabled=english_course_enabled(),
        copy_map=_ENGLISH_DEMO_COPY,
        choices=(
            ("bill", "Give me coffee now."),
            ("coffee", "Could I get a flat white to go, please?"),
            ("direction", "Where is the nearest station?"),
        ),
        correct_key="coffee",
        course_code="en",
        course_badge="EN",
        register_course="en",
        lang_attr="en",
        demo_url_name="english-guest-demo",
        start_url=start,
        start_label="" if on_course else "Начать английский · A1",
        return_url="" if on_course else reverse("home"),
    )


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


_SITEMAP_ROUTE_NAMES = (
    "login",
    "register",
    "public-demo",
    "english-guest-demo",
    "spanish-guest-demo",
    "italian-guest-demo",
    "privacy",
    "terms",
    "pricing",
    "sources",
)


_TERMS_COPY = {
    "ru": {
        "title": "Условия использования и оферта",
        "subtitle": "Правила доступа к LingoFlow, реквизиты и условия возврата в ЕС.",
        "provider_title": "Поставщик сервиса",
        "provider_body": "Vasili Kamisarau, физическое лицо, Польша. Контакт для обращений и возвратов:",
        "service_title": "Что входит в сервис",
        "service_body": "LingoFlow предоставляет веб-доступ к курсам польского, испанского, английского и итальянского языков, чтению с озвучкой, карточкам и повторению. Базовый доступ предоставляется бесплатно; расширенные функции Pro будут доступны по отдельному тарифу после подключения оплаты.",
        "eu_title": "Право на отказ и возврат (ЕС)",
        "eu_body": "При покупке цифровой подписки в ЕС действует стандартный 14-дневный срок отказа от договора. Если пользователь запрашивает немедленный доступ к платному цифровому контенту и явно подтверждает согласие на начало исполнения до истечения 14 дней, право на отказ прекращается с момента предоставления доступа (Директива 2011/83/EU). По спорным списаниям напишите нам на email.",
        "pricing_link": "Тарифы Free и Pro",
        "privacy_link": "Приватность и данные",
        "back_label": "Назад",
    },
    "pl": {
        "title": "Regulamin i warunki usługi",
        "subtitle": "Zasady korzystania z LingoFlow, dane usługodawcy i zwroty w UE.",
        "provider_title": "Usługodawca",
        "provider_body": "Vasili Kamisarau, osoba fizyczna, Polska. Kontakt w sprawach wsparcia i zwrotów:",
        "service_title": "Zakres usługi",
        "service_body": "LingoFlow zapewnia dostęp webowy do kursów języka polskiego, hiszpańskiego, angielskiego i włoskiego, czytanek z lektorem, fiszek i powtórek. Podstawowy dostęp jest bezpłatny; rozszerzone funkcje Pro będą dostępne po uruchomieniu płatności.",
        "eu_title": "Prawo odstąpienia i zwroty (UE)",
        "eu_body": "Przy zakupie subskrypcji cyfrowej w UE obowiązuje 14-dniowe prawo odstąpienia od umowy. Jeśli użytkownik wyrazi wyraźną zgodę na natychmiastowe rozpoczęcie świadczenia treści cyfrowych przed upływem 14 dni, prawo odstąpienia wygasa z chwilą uzyskania dostępu (Dyrektywa 2011/83/UE). W sprawach rozliczeń prosimy o kontakt e-mail.",
        "pricing_link": "Plany Free i Pro",
        "privacy_link": "Prywatność i dane",
        "back_label": "Wstecz",
    },
    "en": {
        "title": "Terms of Service",
        "subtitle": "LingoFlow usage terms, operator details, and EU refund rules.",
        "provider_title": "Service operator",
        "provider_body": "Vasili Kamisarau, individual, Poland. Contact for support and refund requests:",
        "service_title": "Scope of service",
        "service_body": "LingoFlow provides web access to Polish, Spanish, English, and Italian courses, audio readings, flashcards, and spaced review. Core learning features are free; optional Pro features will be offered once paid billing is enabled.",
        "eu_title": "Right of withdrawal and refunds (EU)",
        "eu_body": "Digital subscriptions in the EU carry a 14-day statutory right of withdrawal. Where you request immediate digital access and explicitly acknowledge losing the withdrawal right once performance begins, the right expires upon access (Directive 2011/83/EU). Contact us by email for any billing issues.",
        "pricing_link": "Free & Pro plans",
        "privacy_link": "Privacy & data",
        "back_label": "Back",
    },
}

_PRICING_COPY = {
    "ru": {
        "title": "Тарифы LingoFlow",
        "subtitle": "Базовое обучение бесплатно. Платный уровень Pro готовится к запуску.",
        "free_name": "Free",
        "free_price": "0 €",
        "free_items": (
            "Дневной план «Сегодня» и прогресс",
            "Курсы PL (A1–C2), ES, EN и IT (A1–B2)",
            "Чтение с озвучкой, словарь и карточки",
            "Интервальное повторение и работа над ошибками",
        ),
        "pro_name": "Pro",
        "pro_price": "Скоро",
        "pro_items": (
            "Всё из плана Free",
            "Расширенный ИИ-разбор письма и речи",
            "Дополнительные тренажёры и углублённая практика",
        ),
        "cta_guest": "Создать аккаунт бесплатно",
        "cta_user": "К занятиям",
        "pro_cta": "Оформить Pro",
        "pro_active": "План Pro активен",
        "terms_link": "Условия и правила возврата в ЕС",
        "back_label": "Назад",
    },
    "pl": {
        "title": "Plany LingoFlow",
        "subtitle": "Podstawowa nauka jest bezpłatna. Plan Pro jest w przygotowaniu.",
        "free_name": "Free",
        "free_price": "0 €",
        "free_items": (
            "Plan dnia «Dzisiaj» i postępy",
            "Kursy PL (A1–C2), ES, EN i IT (A1–B2)",
            "Czytanie z lektorem, słownik i fiszki",
            "Powtórki interwałowe i praca nad błędami",
        ),
        "pro_name": "Pro",
        "pro_price": "Wkrótce",
        "pro_items": (
            "Wszystko z planu Free",
            "Rozszerzona analiza pisania i mowy z AI",
            "Dodatkowe ćwiczenia i pogłębiona praktyka",
        ),
        "cta_guest": "Załóż darmowe konto",
        "cta_user": "Przejdź do nauki",
        "pro_cta": "Wybierz Pro",
        "pro_active": "Plan Pro aktywny",
        "terms_link": "Regulamin i zwroty w UE",
        "back_label": "Wstecz",
    },
    "en": {
        "title": "LingoFlow Plans",
        "subtitle": "Core learning is free. Pro subscription is coming soon.",
        "free_name": "Free",
        "free_price": "€0",
        "free_items": (
            "Daily «Today» plan and progress tracking",
            "PL (A1–C2), ES, EN, and IT (A1–B2) courses",
            "Audio reading, personal dictionary, and flashcards",
            "Spaced review and mistake practice",
        ),
        "pro_name": "Pro",
        "pro_price": "Coming soon",
        "pro_items": (
            "Everything in Free",
            "Extended AI writing and speaking feedback",
            "Extra drills and deeper practice",
        ),
        "cta_guest": "Create a free account",
        "cta_user": "Continue learning",
        "pro_cta": "Upgrade to Pro",
        "pro_active": "Pro plan active",
        "terms_link": "Terms & EU refund rules",
        "back_label": "Back",
    },
}


@require_safe
def terms_view(request):
    locale = interface_language()
    copy = _TERMS_COPY.get(locale, _TERMS_COPY["ru"])
    return _private(render(request, "terms.html", {"terms": copy}))


@require_safe
def pricing_view(request):
    from polskiflow.billing import billing_enabled, request_has_pro_plan

    locale = interface_language()
    copy = dict(_PRICING_COPY.get(locale, _PRICING_COPY["ru"]))
    enabled = billing_enabled()
    if enabled:
        copy["pro_price"] = settings.PRO_MONTHLY_PRICE_EUR
        copy["subtitle"] = {
            "ru": "Базовый курс бесплатен; подписка Pro открывает расширенную ИИ-проверку.",
            "pl": "Podstawowy kurs jest bezpłatny; plan Pro odblokowuje rozszerzone sprawdzanie AI.",
            "en": "Core courses are free; Pro unlocks extended AI writing and speaking feedback.",
        }.get(locale, copy["subtitle"])
    copy["portal_cta"] = {
        "ru": "Управлять подпиской / Отменить",
        "pl": "Zarządzaj subskrypcją / Anuluj",
        "en": "Manage or cancel subscription",
    }.get(locale, "Manage or cancel subscription")
    checkout_state = request.GET.get("checkout", "")
    checkout_notice = ""
    if checkout_state == "success":
        checkout_notice = {
            "ru": "Оплата получена. Статус Pro обновится автоматически в течение минуты.",
            "pl": "Płatność otrzymana. Status Pro zaktualizuje się automatycznie w ciągu minuty.",
            "en": "Payment received. Your Pro status will activate automatically within a minute.",
        }.get(locale, "")
    elif checkout_state == "cancel":
        checkout_notice = {
            "ru": "Оформление отменено. Списания не было.",
            "pl": "Płatność anulowana. Nie pobrano opłaty.",
            "en": "Checkout canceled. You were not charged.",
        }.get(locale, "")
    is_pro = request_has_pro_plan(request)
    return _private(render(request, "pricing.html", {
        "pricing": copy,
        "billing_enabled": enabled,
        "is_pro": is_pro,
        "checkout_notice": checkout_notice,
    }))


@require_safe
def robots_txt(_request):
    origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /account/",
        "Disallow: /admin/",
        "Disallow: /billing/",
        "Disallow: /metrics/",
        "Disallow: /profile/",
        "Disallow: /api/",
        "Disallow: /practice/",
        "Disallow: /learn/",
        "Disallow: /course/",
        "Disallow: /history/",
        "Disallow: /progress/",
        "Disallow: /mistakes/",
        "Disallow: /dictionary/",
        "Disallow: /search/",
        f"Sitemap: {origin}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_safe
def sitemap_xml(_request):
    origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
    urls = "\n".join(
        f"  <url><loc>{escape(origin + reverse(name))}</loc></url>"
        for name in _SITEMAP_ROUTE_NAMES
    )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n"
    )
    return HttpResponse(body, content_type="application/xml; charset=utf-8")
