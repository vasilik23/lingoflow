"""Public pages, sitemap, robots, legal/pricing, and interface language switch."""
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from django.views.i18n import set_language

from polskiflow.spanish_lessons import interface_language


def _private(response):
    response['Cache-Control'] = 'private, no-store'
    return response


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


_SITEMAP_ROUTE_NAMES = (
    "login",
    "register",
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
        raw_price = settings.PRO_MONTHLY_PRICE_EUR
        if raw_price == "€7 / мес":
            copy["pro_price"] = {"ru": "€7 / мес", "pl": "7 € / mies.", "en": "€7 / mo"}.get(locale, raw_price)
        else:
            copy["pro_price"] = raw_price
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
