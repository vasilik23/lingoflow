"""Wave 1 interactive practice drills: Matching Pairs and Hands-free Shadowing (PL + ES)."""

from __future__ import annotations

import random

from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from polskiflow.audio_cdn import audio_static_url
from polskiflow.auth_views import require_browser_user
from polskiflow.domain.flashcard_audio import flashcard_audio_url
from polskiflow.learning.models import Flashcard
from polskiflow.learning.templatetags.ui import ui_text
from polskiflow.progress_store import load_profile_level
from polskiflow.spanish_lessons import LESSONS as ES_LESSONS, interface_language
from polskiflow.study_mode import active_web_code
from polskiflow.word_deck_data import DECKS

PL_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
ES_LEVELS = ("A1", "A2", "B1", "B2")
IT_LEVELS = ("A1", "A2", "B1", "B2")
EN_LEVELS = ("A1", "A2", "B1", "B2")

COPY = {
    "ru": {
        "pairs_instructions": "Выбери выражение и его перевод. Начать можно с любой колонки.",
        "pairs_retry": "Попробуй другую пару.",
        "shadowing_instructions": "Послушай фразу и повтори её вслух во время паузы.",
        "shadowing_audio_error": "Запись не воспроизвелась. Попробуй ещё раз или перейди дальше.",
        "empty": "На этом уровне пока нет заданий.",
        "needs_js": "Для этого тренажёра нужен JavaScript.",
        "speed_label": "Скорость воспроизведения",
        "back": "Практика",
        "pairs_title": "Пары",
        "pairs_done": "Раунд пройден!",
        "pairs_next": "Ещё раунд",
        "pairs_errors": "Промахов",
        "shadowing_title": "Слушай и повторяй",
        "shadowing_start": "Старт",
        "shadowing_pause": "Пауза",
        "shadowing_repeat": "Повтори вслух",
        "shadowing_replay": "Ещё раз",
        "shadowing_next": "Дальше",
        "shadowing_done": "Сессия завершена!",
        "shadowing_restart": "Заново",
        "speed_normal": "1×",
        "speed_slow": "0.8×",
    },
    "pl": {
        "pairs_instructions": "Wybierz wyrażenie i jego tłumaczenie. Zacznij od dowolnej kolumny.",
        "pairs_retry": "Spróbuj połączyć inną parę.",
        "shadowing_instructions": "Posłuchaj zwrotu i powtórz go na głos podczas przerwy.",
        "shadowing_audio_error": "Nie udało się odtworzyć nagrania. Spróbuj ponownie lub przejdź dalej.",
        "empty": "Na tym poziomie nie ma jeszcze ćwiczeń.",
        "needs_js": "To ćwiczenie wymaga JavaScriptu.",
        "speed_label": "Tempo odtwarzania",
        "back": "Praktyka",
        "pairs_title": "Pary",
        "pairs_done": "Runda ukończona!",
        "pairs_next": "Kolejna runda",
        "pairs_errors": "Pomyłki",
        "shadowing_title": "Słuchaj i powtarzaj",
        "shadowing_start": "Start",
        "shadowing_pause": "Pauza",
        "shadowing_repeat": "Powtórz na głos",
        "shadowing_replay": "Jeszcze raz",
        "shadowing_next": "Dalej",
        "shadowing_done": "Sesja ukończona!",
        "shadowing_restart": "Od nowa",
        "speed_normal": "1×",
        "speed_slow": "0.8×",
    },
    "en": {
        "pairs_instructions": "Match each expression with its translation. Start in either column.",
        "pairs_retry": "Try another pair.",
        "shadowing_instructions": "Listen to the phrase and say it aloud during the pause.",
        "shadowing_audio_error": "The recording didn’t play. Try again or move to the next phrase.",
        "empty": "There are no exercises at this level yet.",
        "needs_js": "This exercise requires JavaScript.",
        "speed_label": "Playback speed",
        "back": "Practice",
        "pairs_title": "Matching pairs",
        "pairs_done": "Round complete!",
        "pairs_next": "Next round",
        "pairs_errors": "Misses",
        "shadowing_title": "Listen & repeat",
        "shadowing_start": "Start",
        "shadowing_pause": "Pause",
        "shadowing_repeat": "Repeat aloud",
        "shadowing_replay": "Replay",
        "shadowing_next": "Next",
        "shadowing_done": "Session complete!",
        "shadowing_restart": "Restart",
        "speed_normal": "1×",
        "speed_slow": "0.8×",
    },
}


def drill_copy(lang: str | None = None) -> dict[str, str]:
    code = lang or interface_language()
    return COPY.get(code, COPY["ru"])


def _selected_level(request, study_lang: str) -> tuple[str, tuple[str, ...]]:
    if study_lang == "es":
        levels = ES_LEVELS
    elif study_lang == "it-pilot":
        levels = IT_LEVELS
    elif study_lang == "en":
        levels = EN_LEVELS
    else:
        levels = PL_LEVELS
    raw = request.GET.get("level", "").strip().upper()
    if raw in levels:
        return raw, levels
    user = getattr(request, "supabase_user", None)
    if study_lang == "es":
        from polskiflow.spanish_level import spanish_level_preference

        preferred = spanish_level_preference(request)
    elif study_lang in {"it-pilot", "en"}:
        from polskiflow.package_level import package_course_level
        preferred = package_course_level(request, study_lang)
    else:
        preferred = str(load_profile_level(request.supabase_access_token, user.id) or "").upper()
    if preferred in levels:
        return preferred, levels
    return "A1", levels


def _word_deck_pool(course: str, level: str, ui_lang: str) -> list[dict]:
    from polskiflow.word_deck_data import COURSE_COLUMNS
    from polskiflow.word_listen import _audio

    level_decks = DECKS.get(level.lower(), {})
    term_col = COURSE_COLUMNS[course]
    gloss_col = 3 if (course == "en" and ui_lang == "en") else {"ru": 3, "pl": 5 if course == "pl" else 0, "en": 4}.get(ui_lang, 3)
    items: list[dict] = []
    seen: set[str] = set()
    for topic, (_, words) in level_decks.items():
        for pos, row in enumerate(words, 1):
            term = row[term_col].strip()
            if not term or term.lower() in seen:
                continue
            seen.add(term.lower())
            audio = _audio(course, level.lower(), topic, pos)
            items.append({
                "id": f"{course}-{level.lower()}-{topic}-{pos}",
                "term": term,
                "translation": row[gloss_col],
                "example": "",
                "audio_normal": audio,
                "audio_slow": audio,
            })
    return items


def _polish_flashcard_pool(level: str, ui_lang: str) -> list[dict]:
    cards = (
        Flashcard.objects.filter(
            is_active=True,
            lesson_links__lesson__is_active=True,
            lesson_links__lesson__topic__course__level=level,
        )
        .distinct()
        .order_by("position", "id")
    )
    items: list[dict] = []
    seen: set[str] = set()
    for card in cards:
        term = card.polish.strip()
        if not term or term.lower() in seen:
            continue
        seen.add(term.lower())
        translation = ui_text(card.translation)
        audio = flashcard_audio_url(term)
        items.append({
            "id": card.id,
            "term": term,
            "translation": translation,
            "example": card.example or "",
            "audio_normal": audio or "",
            "audio_slow": audio or "",
        })
    return items


def _spanish_pairs_pool(level: str, ui_lang: str) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for deck_item in _word_deck_pool("es", level, ui_lang):
        clean = deck_item["term"].strip()
        if not clean or clean.lower() in seen:
            continue
        seen.add(clean.lower())
        items.append(deck_item)
    for lesson in ES_LESSONS:
        if lesson.level != level:
            continue
        vocab = lesson.vocab.get(ui_lang) or lesson.vocab.get("ru") or ()
        for idx, (term, translation) in enumerate(vocab):
            clean = term.strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            items.append({
                "id": f"{lesson.id}-{idx}",
                "term": clean,
                "translation": translation,
                "audio_normal": "",
            })
    return items


def _spanish_shadowing_pool(level: str, ui_lang: str) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    for lesson in ES_LESSONS:
        if lesson.level != level:
            continue
        copy = lesson.copy.get(ui_lang) or lesson.copy["ru"]
        seen.add(lesson.phrase.strip().lower())
        items.append({
            "id": lesson.id,
            "term": lesson.phrase,
            "translation": copy[-1],  # Recall prompt for the recorded phrase, not the lesson title.
            "example": lesson.dialogue_es[0] if lesson.dialogue_es else "",
            "audio_normal": audio_static_url(f"polskiflow/audio/spanish/{lesson.id}-phrase-normal.mp3"),
            "audio_slow": audio_static_url(f"polskiflow/audio/spanish/{lesson.id}-phrase-slow.mp3"),
        })
    for deck_item in _word_deck_pool("es", level, ui_lang):
        clean = deck_item["term"].strip()
        if not clean or clean.lower() in seen or not deck_item.get("audio_normal"):
            continue
        seen.add(clean.lower())
        items.append(deck_item)
    return items


def _choose_unambiguous_pairs(pool: list[dict], limit: int = 5) -> list[dict]:
    chosen = []
    translations: set[str] = set()
    for item in random.sample(pool, len(pool)):
        # Identical visible answers must never have different match IDs in one round.
        answer = " ".join(item["translation"].split()).casefold()
        if not answer or answer in translations:
            continue
        translations.add(answer)
        chosen.append(item)
        if len(chosen) == limit:
            break
    return chosen


def drill_fallback_notice(level: str, pool_level: str, ui_lang: str) -> str:
    if level == pool_level:
        return ""
    if ui_lang == "pl":
        return f"Ćwiczenia dla poziomu {level} są w przygotowaniu — pokazujemy zadania {pool_level}."
    if ui_lang == "en":
        return f"Drills for {level} are still in progress — showing {pool_level} tasks."
    return f"Задания уровня {level} пока в разработке — показываем {pool_level}."


def record_drill_completion(request, study_lang: str, lesson_id: str) -> bool:
    """Persist quick-trainer or word-deck completion to study_lesson_state (best-effort)."""
    from django.conf import settings
    from django.utils import timezone
    from polskiflow.study_review_store import finish_study_lesson

    if not getattr(settings, "STUDY_ACCOUNT_SYNC_ENABLED", False):
        return False
    user = getattr(request, "supabase_user", None)
    token = getattr(request, "supabase_access_token", None)
    if not user or not token or not study_lang or not lesson_id:
        return False
    row = finish_study_lesson(token, user.id, study_lang, lesson_id, timezone.localdate())
    return bool(row and row.completed_on)


@never_cache
@require_browser_user
@require_safe
def practice_pairs_view(request):
    study_lang = active_web_code(request)
    ui_lang = interface_language()
    level, levels = _selected_level(request, study_lang)
    if study_lang == "es":
        pool = _spanish_pairs_pool(level, ui_lang)
    elif study_lang in {"it-pilot", "en"}:
        pool = _word_deck_pool(study_lang, level, ui_lang)
    else:
        pool = _polish_flashcard_pool(level, ui_lang)

    chosen = _choose_unambiguous_pairs(pool)
    left_cards = [{"id": item["id"], "text": item["term"], "audio": item.get("audio_normal", "")} for item in chosen]
    right_cards = [{"id": item["id"], "text": item["translation"]} for item in chosen]
    random.shuffle(right_cards)

    from_words = request.GET.get("from") == "words"
    words_back = {"ru": "Слова", "pl": "Słowa", "en": "Words"}.get(ui_lang, "Слова")
    copy = drill_copy(ui_lang)
    return render(request, "practice_pairs.html", {
        "copy": copy,
        "study_lang": study_lang,
        "lang_attr": "it" if study_lang == "it-pilot" else study_lang,
        "level": level,
        "levels": levels,
        "left_cards": left_cards,
        "right_cards": right_cards,
        "total_pairs": len(chosen),
        "from_words": from_words,
        "back_label": words_back if from_words else copy["back"],
        "practice_url": reverse("word-decks") if from_words else reverse("practice-hub"),
        "navigation_section_override": "words" if from_words else "practice",
    })


@never_cache
@require_browser_user
@require_safe
def practice_shadowing_view(request):
    study_lang = active_web_code(request)
    ui_lang = interface_language()
    level, levels = _selected_level(request, study_lang)
    if study_lang == "es":
        pool = _spanish_shadowing_pool(level, ui_lang)
    elif study_lang in {"it-pilot", "en"}:
        pool = [item for item in _word_deck_pool(study_lang, level, ui_lang) if item.get("audio_normal")]
    else:
        pool = [item for item in _polish_flashcard_pool(level, ui_lang) if item.get("audio_normal")]

    sample_size = min(8, len(pool))
    if study_lang == "es" and sample_size:
        lesson_items = [item for item in pool if "/audio/spanish/" in (item.get("audio_normal") or "")]
        extra_items = [item for item in pool if "/audio/spanish/" not in (item.get("audio_normal") or "")]
        lesson_take = min(len(lesson_items), max(sample_size - len(extra_items), min(4, sample_size)))
        chosen = random.sample(lesson_items, lesson_take) + random.sample(extra_items, sample_size - lesson_take)
    else:
        chosen = random.sample(pool, sample_size) if sample_size else []
    focus_cues = {
        "ru": (
            "Фокус: повтори в том же ритме и ударении",
            "Фокус: соблюдай паузы и интонацию фразы",
            "Фокус: чётко произноси окончания слов",
        ),
        "pl": (
            "Fokus: powtórz w tym samym rytmie i z tym samym akcentem",
            "Fokus: zachowaj pauzy i intonację zdania",
            "Fokus: wymawiaj wyraźnie końcówki wyrazów",
        ),
        "en": (
            "Focus: match the stress and rhythm",
            "Focus: keep natural pauses and intonation",
            "Focus: pronounce word endings clearly",
        ),
    }.get(ui_lang, ("Focus: match the stress and rhythm", "Focus: keep natural pauses and intonation", "Focus: pronounce word endings clearly"))
    chosen = [{**item, "focus": focus_cues[i % len(focus_cues)]} for i, item in enumerate(chosen)]
    from_words = request.GET.get("from") == "words"
    words_back = {"ru": "Слова", "pl": "Słowa", "en": "Words"}.get(ui_lang, "Слова")
    copy = drill_copy(ui_lang)
    return render(request, "practice_shadowing.html", {
        "copy": copy,
        "study_lang": study_lang,
        "lang_attr": "it" if study_lang == "it-pilot" else study_lang,
        "level": level,
        "levels": levels,
        "items": chosen,
        "from_words": from_words,
        "back_label": words_back if from_words else copy["back"],
        "practice_url": reverse("word-decks") if from_words else reverse("practice-hub"),
        "navigation_section_override": "words" if from_words else "practice",
    })
