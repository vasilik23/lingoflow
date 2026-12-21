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


_SITEMAP_ROUTE_NAMES = (
    "login",
    "register",
    "public-demo",
    "spanish-guest-demo",
    "italian-guest-demo",
    "privacy",
    "sources",
)


@require_safe
def robots_txt(_request):
    origin = settings.PUBLIC_APP_ORIGIN.rstrip("/")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /account/",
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
