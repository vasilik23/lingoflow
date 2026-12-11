"""Spanish mistake queue: captures reading quiz mistakes and lets learners clear them."""

from __future__ import annotations

from django.conf import settings
from django.core import signing
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.spanish_lessons import interface_language
from polskiflow.study_mode import active_code

MISTAKE_COOKIE = "lingoflow_es_mistakes"
MISTAKE_SALT = "lingoflow.es.mistakes.v1"
MISTAKE_COOKIE_MAX_AGE = 60 * 60 * 24 * 30
MISTAKE_STORAGE_PREFIX = "es-err-"
MAX_MISTAKES = 30

COPY = {
    "ru": {
        "title": "Ошибки в чтении",
        "back": "Практика",
        "check": "Проверить",
        "fixed": "Исправлено — убрано из очереди.",
        "still_wrong": "Пока неверно — осталось в очереди.",
        "correct_answer": "Верный ответ:",
        "open_reading": "Открыть текст",
        "empty_title": "Ошибок в очереди нет",
        "empty_cta": "К текстам для чтения",
        "remaining": "В очереди",
    },
    "pl": {
        "title": "Błędy w czytaniu",
        "back": "Praktyka",
        "check": "Sprawdź",
        "fixed": "Poprawiono — usunięto z kolejki.",
        "still_wrong": "Jeszcze błędnie — zostaje w kolejce.",
        "correct_answer": "Poprawna odpowiedź:",
        "open_reading": "Otwórz tekst",
        "empty_title": "Brak błędów w kolejce",
        "empty_cta": "Do tekstów do czytania",
        "remaining": "W kolejce",
    },
    "en": {
        "title": "Reading mistakes",
        "back": "Practice",
        "check": "Check",
        "fixed": "Fixed — removed from the queue.",
        "still_wrong": "Not quite — kept in the queue.",
        "correct_answer": "Correct answer:",
        "open_reading": "Open text",
        "empty_title": "No mistakes in the queue",
        "empty_cta": "Go to reading texts",
        "remaining": "In queue",
    },
}


def mistake_copy(lang: str | None = None) -> dict[str, str]:
    code = lang or interface_language()
    return COPY.get(code, COPY["ru"])


def mistake_key(reading_id: str, question_id: str) -> str:
    return f"reading:{reading_id}:{question_id}"


def mistake_storage_id(reading_id: str, question_id: str) -> str:
    return f"{MISTAKE_STORAGE_PREFIX}{reading_id}-{question_id}"


def _storage_id_to_key_map() -> dict[str, str]:
    from polskiflow.spanish_reading import READINGS

    return {
        mistake_storage_id(reading.id, question.id): mistake_key(reading.id, question.id)
        for reading in READINGS
        for question in reading.questions
    }


def _key_to_storage_id(key: str) -> str | None:
    parts = key.split(":", 2)
    if len(parts) == 3 and parts[0] == "reading":
        return mistake_storage_id(parts[1], parts[2])
    return None


def _account_store_key(request):
    from polskiflow.spanish_pilot import _store_key

    return _store_key(request)


def sync_mistake_changes(request, added: list[str], removed: list[str]) -> None:
    """Persist mistake queue deltas to Supabase study_lesson_state (0 new migrations)."""
    store_key = _account_store_key(request)
    if not store_key:
        return
    from polskiflow.study_review_store import save_study_phrase, unsave_study_phrase

    today = timezone.localdate()
    for key in added:
        sid = _key_to_storage_id(key)
        if sid:
            save_study_phrase(*store_key, sid, today)
    for key in removed:
        sid = _key_to_storage_id(key)
        if sid:
            unsave_study_phrase(*store_key, sid)


def _owner_key(request) -> str:
    user = getattr(request, "supabase_user", None)
    return str(getattr(user, "id", "") or "guest")


def _valid_keys_map() -> dict[str, tuple[object, object]]:
    from polskiflow.spanish_reading import READINGS

    mapping: dict[str, tuple[object, object]] = {}
    for reading in READINGS:
        for question in reading.questions:
            mapping[mistake_key(reading.id, question.id)] = (reading, question)
    return mapping


def load_spanish_mistakes(request, account_rows=None) -> list[str]:
    valid = _valid_keys_map()
    seen: list[str] = []

    if account_rows is None:
        store_key = _account_store_key(request)
        if store_key:
            from polskiflow.study_review_store import load_study_rows

            account_rows = load_study_rows(*store_key)

    synced_cleared: set[str] = set()
    if isinstance(account_rows, dict):
        sid_map = _storage_id_to_key_map()
        for lesson_id, row in account_rows.items():
            if not lesson_id.startswith(MISTAKE_STORAGE_PREFIX):
                continue
            mapped = sid_map.get(lesson_id)
            if not mapped or mapped not in valid:
                continue
            if getattr(row, "due_on", None) is not None:
                if mapped not in seen:
                    seen.append(mapped)
            else:
                synced_cleared.add(mapped)

    raw = request.COOKIES.get(MISTAKE_COOKIE)
    if raw:
        try:
            payload = signing.loads(raw, salt=MISTAKE_SALT, max_age=MISTAKE_COOKIE_MAX_AGE)
        except signing.BadSignature:
            payload = None
        if isinstance(payload, dict):
            owner = str(payload.get("owner") or "")
            items = payload.get("items")
            if owner and constant_time_compare(owner, _owner_key(request)) and isinstance(items, list):
                for key in items:
                    if isinstance(key, str) and key in valid and key not in seen and key not in synced_cleared:
                        seen.append(key)
    return seen[:MAX_MISTAKES]


def write_spanish_mistakes(response, request, keys: list[str]) -> None:
    cleaned = keys[:MAX_MISTAKES]
    if not cleaned:
        response.delete_cookie(MISTAKE_COOKIE, path="/")
        return
    signed = signing.dumps(
        {"owner": _owner_key(request), "items": cleaned},
        salt=MISTAKE_SALT,
    )
    response.set_cookie(
        MISTAKE_COOKIE,
        signed,
        max_age=MISTAKE_COOKIE_MAX_AGE,
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path="/",
    )


def apply_reading_quiz_results(current: list[str], reading_id: str, results: list[dict]) -> list[str]:
    updated = list(current)
    for item in results:
        key = mistake_key(reading_id, item["id"])
        if item["is_correct"]:
            if key in updated:
                updated.remove(key)
        else:
            if key in updated:
                updated.remove(key)
            updated.insert(0, key)
    return updated[:MAX_MISTAKES]


def _resolve_item(key: str, lang: str) -> dict | None:
    valid = _valid_keys_map()
    pair = valid.get(key)
    if not pair:
        return None
    reading, question = pair
    return {
        "key": key,
        "reading_id": reading.id,
        "reading_title": reading.title_es,
        "reading_url": reverse("spanish-reading-detail", kwargs={"reading_id": reading.id}),
        "level": reading.level,
        "prompt": question.prompt.get(lang, question.prompt["ru"]),
        "options": question.options,
        "correct": question.correct,
        "correct_text": question.options[question.correct],
        "explanation": question.explanation.get(lang, question.explanation["ru"]),
    }


@never_cache
@require_browser_user
@require_http_methods(["GET", "HEAD", "POST"])
def spanish_mistakes_view(request):
    if not settings.SPANISH_CAFE_PILOT_OPEN_TO_LEARNERS:
        raise Http404
    if active_code(request.supabase_user) != "es":
        return redirect("practice-hub")

    lang = interface_language()
    copy = mistake_copy(lang)
    queue = load_spanish_mistakes(request)
    feedback = None
    updated_queue: list[str] | None = None

    if request.method == "POST":
        key = request.POST.get("mistake_key", "").strip()
        raw_choice = request.POST.get("choice", "").strip()
        resolved = _resolve_item(key, lang)
        try:
            choice = int(raw_choice)
        except (TypeError, ValueError):
            choice = -1
        if resolved and 0 <= choice < len(resolved["options"]):
            is_correct = choice == resolved["correct"]
            updated_queue = list(queue)
            if is_correct and key in updated_queue:
                updated_queue.remove(key)
                sync_mistake_changes(request, added=[], removed=[key])
            feedback = {
                "is_correct": is_correct,
                "message": copy["fixed"] if is_correct else copy["still_wrong"],
                "prompt": resolved["prompt"],
                "correct_text": resolved["correct_text"],
                "explanation": resolved["explanation"],
            }
            queue = updated_queue

    items = [item for key in queue if (item := _resolve_item(key, lang))]
    response = render(request, "spanish_mistakes.html", {
        "copy": copy,
        "items": items,
        "current": items[0] if items else None,
        "feedback": feedback,
        "practice_url": reverse("practice-hub") + "?view=reviews",
        "reading_url": reverse("spanish-reading-library"),
        "navigation_section_override": "practice",
    })
    if updated_queue is not None:
        write_spanish_mistakes(response, request, updated_queue)
    return response
