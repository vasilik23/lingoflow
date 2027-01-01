"""Owner-scoped review cards backed by the Spanish reader's curated glossary."""

from datetime import timedelta

from django.conf import settings
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from polskiflow.auth_views import require_browser_user
from polskiflow.spanish_lessons import interface_language, ui_copy
from polskiflow.spanish_pilot import (
    _owner_key, _read_vocab_local, _remote_rows, _store_key, _vocab_effective_state,
    finish_vocab_review, save_vocab_selection,
)
from polskiflow.course_navigation import reading_query
from polskiflow.spanish_reading import linked_reading_origin, BY_ID, READINGS
from polskiflow.study_mode import active_code

COPY = {
    "ru": {"mastered": "Освоено слов", "remove": "Убрать из повторения", "save": "Сохранить на повторение"},
    "pl": {"mastered": "Opanowane słowa", "remove": "Usuń z powtórek", "save": "Zapisz do powtórek"},
    "en": {"mastered": "Words mastered", "remove": "Remove from review", "save": "Save for review"},
}


def reading_vocab_key(reading_id, index):
    return f"vocab-read-{reading_id}-{index}"


def reading_vocab_keys():
    return {reading_vocab_key(reading.id, index) for reading in READINGS for index in range(len(reading.glossary))}


def reading_review_items(local, remote, today):
    locale = interface_language()
    column = {"pl": 2, "en": 3}.get(locale, 1)
    items, mastered = [], set()
    for reading in READINGS:
        for index, entry in enumerate(reading.glossary):
            key = reading_vocab_key(reading.id, index)
            due, reviewed, _ = _vocab_effective_state(key, local, remote)
            if due is None:
                continue
            term, meaning = entry[0], entry[column]
            if reviewed and due - reviewed >= timedelta(days=7):
                mastered.add(term.casefold())
            items.append({
                "id": key, "is_vocab": True, "level": reading.level,
                "title": term, "phrase": term, "meaning": meaning,
                "lesson_title": reading.titles.get(locale, reading.title_es),
                "review_url": reverse("spanish-reading-vocab-review", args=[reading.id, index]),
                "due": due, "review_ready": due <= today,
            })
    return items, len(mastered)


def reading_vocab_state(request, reading_id, size):
    local = _read_vocab_local(request, _owner_key(request))
    remote = _remote_rows(request, _store_key(request))
    return [
        _vocab_effective_state(reading_vocab_key(reading_id, index), local, remote)[0] is not None
        for index in range(size)
    ]


def _reading_entry(request, reading_id, index):
    reading = BY_ID.get(reading_id)
    if (not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS or active_code(request.supabase_user) != "es"
            or reading is None or not 0 <= index < len(reading.glossary)):
        raise Http404
    return reading


@never_cache
@require_POST
@require_browser_user
def save_reading_vocab(request, reading_id, index):
    reading = _reading_entry(request, reading_id, index)
    url = reverse("spanish-reading-detail", args=[reading.id])
    level = reading.level if request.POST.get("level") == reading.level else ""
    origin, _ = linked_reading_origin(request.GET, reading)
    suffix = reading_query(level=level, vocab="1", origin=origin)
    if request.POST.get("action") != "remove":
        from polskiflow.dictionary_store import save_personal_word

        locale = interface_language()
        column = {"pl": 2, "en": 3}.get(locale, 1)
        entry = reading.glossary[index]
        save_personal_word(
            request.supabase_access_token,
            request.supabase_user.id,
            word=entry[0],
            translation=entry[column],
            context=reading.titles.get(locale, reading.title_es),
            source_text_id=f"es:{reading.id}",
        )
    return save_vocab_selection(
        request, reading_vocab_key(reading_id, index), reading_id, index,
        f"{url}{suffix}#spanish-reading-text",
    )


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def review_reading_vocab(request, reading_id, index):
    reading = _reading_entry(request, reading_id, index)
    entry = reading.localized()["glossary"][index]
    owner = _owner_key(request)
    local = _read_vocab_local(request, owner)
    key = _store_key(request)
    remote = _remote_rows(request, key)
    vkey = reading_vocab_key(reading_id, index)
    due, reviewed, _ = _vocab_effective_state(vkey, local, remote)
    if due is None:
        return redirect(reverse("practice-hub") + "?view=reviews")
    today = timezone.localdate()
    ready = due <= today
    ui = ui_copy()
    status = 200
    if request.method == "POST":
        action = request.POST.get("action")
        rating = {"review_hard": "hard", "review_recalled": "recalled"}.get(action)
        if not ready or not (
            action == "reviewed" or (rating and settings.SPANISH_SPACED_REVIEW_ENABLED)
        ):
            return HttpResponseBadRequest(ui["sync_error"])
        response = finish_vocab_review(request, owner, local, remote, key, vkey, due, reviewed, today, rating)
        if response is not None:
            return response
        status = 503
    return render(request, "spanish_reading_vocab_review.html", {
        "entry": entry, "ready": ready, "due": due, "ui": ui, "sync_error": status == 503,
        "spaced": settings.SPANISH_SPACED_REVIEW_ENABLED,
        "recall": ui["vocab_recall"].format(meaning=entry["translation"]),
    }, status=status)
