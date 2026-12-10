"""Small course checkpoints assembled from existing, reviewed quiz questions."""

from dataclasses import dataclass
from zlib import crc32

from django.http import Http404
from django.utils import timezone
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from polskiflow.auth_views import require_browser_user
from polskiflow.checkpoint_store import checkpoint_completion_status, load_checkpoint_completions
from polskiflow.content import course_topics, quiz
from polskiflow.domain.choice_answers import InvalidChoice, grade_choice
from polskiflow.spanish_lessons import BY_ID, LESSONS, interface_language
from polskiflow.study_mode import active_code, learn_level_url

COPY = {
    "ru": ("Проверка блока", "Проверить ответы", "Блок освоен", "Попробовать снова", "К урокам", "Блок"),
    "pl": ("Sprawdź blok", "Sprawdź odpowiedzi", "Blok opanowany", "Spróbuj ponownie", "Do lekcji", "Blok"),
    "en": ("Unit checkpoint", "Check answers", "Unit mastered", "Try again", "Back to lessons", "Unit"),
}

SYNC_COPY = {
    "ru": ("Сохранено в аккаунте.", "Синхронизация не подтверждена. Результат доступен в этом браузере.", "Повторить сохранение"),
    "pl": ("Zapisano na koncie.", "Synchronizacja niepotwierdzona. Wynik jest dostępny w tej przeglądarce.", "Ponów zapis"),
    "en": ("Saved to your account.", "Sync is unconfirmed. This result is available in this browser.", "Retry saving"),
}


SPANISH_A1 = (
    (("introductions", "cafe", "a1-family", "a1-restaurant"),
     ("Знакомство и кафе", "Poznawanie ludzi i kawiarnia", "Introductions and cafés")),
    (("directions", "time-transport", "a1-taxi-airport", "a1-hotel"),
     ("Город и путешествия", "Miasto i podróże", "Getting around and travelling")),
    (("shopping", "a1-numbers-prices", "a1-pharmacy", "a1-weather-plans"),
     ("Покупки, здоровье и планы", "Zakupy, zdrowie i plany", "Shopping, health and plans")),
)


@dataclass(frozen=True)
class Unit:
    key: str
    members: tuple[str, ...]
    title: str
    topics: tuple[str, ...] = ()


def _copy():
    return COPY.get(interface_language(), COPY["ru"])


def _language_index():
    return {"pl": 1, "en": 2}.get(interface_language(), 0)


def course_units(language, level, *, topics=None):
    if language == "es":
        if level == "A1":
            return [Unit(members[0], members, titles[_language_index()]) for members, titles in SPANISH_A1]
        ids = [lesson.id for lesson in LESSONS if lesson.level == level]
    elif language == "pl":
        level_topics = [topic for topic in (course_topics() if topics is None else topics)
                        if topic["level"] == level]
        return [
            Unit(group[0]["id"], tuple(topic["id"] for topic in group),
                 f"{_copy()[5]} {start // 4 + 1}", tuple(topic["title"] for topic in group))
            for start in range(0, len(level_topics), 4)
            if (group := level_topics[start:start + 4])
        ]
    else:
        return []
    return [
        Unit(ids[start], tuple(ids[start:start + 4]), f"{_copy()[5]} {start // 4 + 1}")
        for start in range(0, len(ids), 4)
    ]


def _session_key(request):
    return f"unit-checkpoints:{request.supabase_user.id}"


def _receipt(language, level, unit):
    return f"{language}-{level}-{unit.key}"


def checkpoint_links(request, language, level, units, *, include_synced=True):
    saved = getattr(request, "session", {}).get(_session_key(request), ())
    confirmed = load_checkpoint_completions(request, language) if units and include_synced else None
    title, _, badge, *_ = _copy()
    return [
        {"title": unit.title, "label": title, "badge": badge, "topics": unit.topics,
         "passed": _receipt(language, level, unit) in saved or (level, unit.key) in (confirmed or {}),
         "url": reverse("unit-checkpoint", args=[language, level.lower(), unit.key])}
        for unit in units
    ]


def _question(row, key):
    options = list(row["options"])
    offset = crc32(key.encode()) % len(options)
    return {
        **row, "key": key, "options": options[offset:] + options[:offset],
        "correct": (int(row["correct"]) - offset) % len(options),
    }


def checkpoint_questions(language, unit, topics):
    result = []
    for key in unit.members:
        if language == "es":
            lesson = BY_ID.get(key)
            if lesson is None:
                continue
            result.append(_question({
                "prompt": lesson.localized()["retry_question"], "options": lesson.choice_groups[1],
                "correct": lesson.correct_answers[1], "subject": lesson.localized()["title"],
            }, key))
            continue
        topic = topics[key]
        for lesson in reversed(topic["lessons"]):
            if lesson["kind"] not in {"quiz", "grammar"}:
                continue
            questions = quiz(lesson["id"])
            if questions:
                result.append(_question({**questions[0], "subject": topic["title"]}, key))
                break
    return result


def checkpoint_selection(question, index):
    try:
        valid = grade_choice(index, option_count=len(question["options"]), correct_index=question["correct"])
    except InvalidChoice:
        return None, False
    return index, valid


def grade_checkpoint(questions, answers):
    results = []
    for question in questions:
        selected, valid = checkpoint_selection(question, answers.get(question["key"]))
        row = {**question, "selected": selected, "valid": valid}
        if selected is not None:
            row["answer"] = question["options"][question["correct"]]
        results.append(row)
    score = sum(row["valid"] for row in results)
    return {"questions": results, "score": score, "passed": bool(results) and score == len(results)}


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@require_browser_user
def unit_checkpoint(request, language, level, unit_id):
    if language not in {"pl", "es"}:
        raise Http404
    if active_code(request.supabase_user) != language:
        return redirect("learn-hub")

    level = level.upper()
    topics = course_topics() if language == "pl" else []
    units = course_units(language, level, topics=topics)
    unit = next((item for item in units if item.key == unit_id), None)
    if unit is None:
        raise Http404

    questions = checkpoint_questions(language, unit, {topic["id"]: topic for topic in topics})
    if not questions:
        raise Http404
    submitted = request.method == "POST"
    selections = {}
    if submitted:
        for question in questions:
            selected = request.POST.get(question["key"], "")
            selections[question["key"]] = next(
                (i for i in range(len(question["options"])) if str(i) == selected), None,
            )
    result = grade_checkpoint(questions, selections)
    passed = submitted and result["passed"]
    completion_status, _ = checkpoint_completion_status(
        request, language, level, unit_id, passed=passed, today=timezone.localdate(),
    )
    if passed:
        session_key = _session_key(request)
        saved = set(request.session.get(session_key, ()))
        saved.add(_receipt(language, level, unit))
        request.session[session_key] = sorted(saved)

    title, check, badge, retry, back = _copy()[:5]
    saved_copy, unconfirmed_copy, retry_save_copy = SYNC_COPY.get(interface_language(), SYNC_COPY["ru"])
    return render(request, "unit_checkpoint.html", {
        "unit": unit, "level": level, "language": language, "questions": result["questions"],
        "score": result["score"], "submitted": submitted, "passed": passed, "title": title,
        "check": check, "badge": badge, "retry": retry, "back": back,
        "completion_status": completion_status, "saved_copy": saved_copy, "unconfirmed_copy": unconfirmed_copy,
        "retry_save_copy": retry_save_copy,
        "back_url": learn_level_url(level) if language == "es" else reverse("course") + f"?level={level}",
    })
