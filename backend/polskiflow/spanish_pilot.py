"""A small opt-in Spanish lesson. The pilot never writes to the Polish stores."""

from datetime import date, timedelta

from django.conf import settings
from django.core import signing
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.translation import gettext, gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user

COOKIE_NAME = "lingoflow_es_cafe_review"
COOKIE_PATH = "/pilot/es/a1/cafe/"
COOKIE_SALT = "lingoflow.es.cafe.review.v1"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30
PHRASE = "Un café con leche, por favor."
QUESTIONS = {
    "start": (
        _("Как заказать кофе с молоком?"),
        ("Un café con leche, por favor.", "Un café solo, por favor."),
    ),
    "retry": (
        _("Как заказать чай с лимоном?"),
        ("Un té solo, por favor.", "Un té con limón, por favor."),
    ),
}
CORRECT = {"start": "0", "retry": "1"}


def _owner_key(request):
    return salted_hmac(
        "lingoflow.es.cafe.owner.v1",
        str(request.supabase_user.id),
        algorithm="sha256",
    ).hexdigest()


def _cookie_name(owner_key):
    return f"{COOKIE_NAME}_{owner_key[:24]}"


def _read_due(request, owner_key):
    try:
        data = request.get_signed_cookie(
            _cookie_name(owner_key), default="", salt=COOKIE_SALT, max_age=COOKIE_MAX_AGE
        )
        key, day = data.split(":", 1)
        if constant_time_compare(key, owner_key):
            return date.fromisoformat(day)
    except ValueError:
        pass
    return None


def _schedule(response, owner_key, day):
    response.set_signed_cookie(
        _cookie_name(owner_key),
        f"{owner_key}:{day.isoformat()}",
        salt=COOKIE_SALT,
        max_age=COOKIE_MAX_AGE,
        path=COOKIE_PATH,
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite="Lax",
    )
    return response


def _go(phase="start"):
    response = redirect("spanish-cafe-pilot", preserve_request=False)
    if phase != "start":
        response["Location"] += f"?phase={phase}"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
def spanish_cafe_pilot(request):
    if not (settings.SPANISH_CAFE_PILOT_ENABLED or settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS):
        raise Http404
    response = _spanish_cafe(request)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_browser_user
def _spanish_cafe(request):
    if (
        not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS
        and str(request.supabase_user.id) not in settings.SPANISH_CAFE_PILOT_USERS
    ):
        raise Http404

    owner_key = _owner_key(request)
    today = timezone.localdate()
    due = _read_due(request, owner_key)
    phase = request.GET.get("phase", "start")
    if phase not in {"start", "retry", "retry-again", "write", "done", "review"}:
        raise Http404

    if request.method == "POST":
        action = request.POST.get("action")
        if action in QUESTIONS:
            answer = request.POST.get("answer")
            if answer not in {"0", "1"}:
                return HttpResponseBadRequest(gettext("Выбери один из вариантов."))
            if answer == CORRECT[action]:
                return _go("write")
            return _go("retry" if action == "start" else "retry-again")
        if action == "save" and phase == "write":
            response = _go("done")
            return response if due is not None else _schedule(
                response, owner_key, today + timedelta(days=1)
            )
        if action == "reviewed" and phase == "done" and due is not None and due <= today:
            return _schedule(_go("done"), owner_key, today + timedelta(days=1))
        return HttpResponseBadRequest(gettext("Этот шаг сейчас недоступен."))

    if phase == "review":
        return _go("done" if due is not None else "start")
    if phase == "done" and due is None:
        return _go("write")

    question_key = "retry" if phase == "retry-again" else phase
    question, choices = QUESTIONS.get(question_key, ("", ()))
    return render(request, "spanish_cafe_pilot.html", {
        "phase": phase,
        "open_to_learners": settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS,
        "question_key": question_key,
        "question": question,
        "choices": choices,
        "phrase": PHRASE,
        "due": due,
        "review_ready": due is not None and due <= today,
    })
