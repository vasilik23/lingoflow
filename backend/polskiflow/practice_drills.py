"""Wave 1 interactive practice drills: Matching Pairs and Hands-free Shadowing (PL + ES)."""

from __future__ import annotations

import json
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
from polskiflow.study_mode import active_code

PL_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
ES_LEVELS = ("A1", "A2", "B1", "B2")

COPY = {
    "ru": {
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
    levels = ES_LEVELS if study_lang == "es" else PL_LEVELS
    raw = request.GET.get("level", "").strip().upper()
    if raw in levels:
        return raw, levels
    user = getattr(request, "supabase_user", None)
    if study_lang == "es":
        from polskiflow.spanish_level import spanish_level_preference

        preferred = spanish_level_preference(request)
    else:
        preferred = str(load_profile_level(request.supabase_access_token, user.id) or "").upper()
    if preferred in levels:
        return preferred, levels
    return "A1", levels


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
    for lesson in ES_LESSONS:
        if lesson.level != level:
            continue
        copy = lesson.copy.get(ui_lang) or lesson.copy["ru"]
        items.append({
            "id": lesson.id,
            "term": lesson.phrase,
            "translation": copy[0],
            "example": lesson.dialogue_es[0] if lesson.dialogue_es else "",
            "audio_normal": audio_static_url(f"polskiflow/audio/spanish/{lesson.id}-phrase-normal.mp3"),
            "audio_slow": audio_static_url(f"polskiflow/audio/spanish/{lesson.id}-phrase-slow.mp3"),
        })
    return items


@never_cache
@require_browser_user
@require_safe
def practice_pairs_view(request):
    study_lang = active_code(request.supabase_user)
    ui_lang = interface_language()
    level, levels = _selected_level(request, study_lang)
    pool = _spanish_pairs_pool(level, ui_lang) if study_lang == "es" else _polish_flashcard_pool(level, ui_lang)

    sample_size = min(5, len(pool))
    chosen = random.sample(pool, sample_size) if sample_size else []
    left_cards = [{"id": item["id"], "text": item["term"], "audio": item.get("audio_normal", "")} for item in chosen]
    right_cards = [{"id": item["id"], "text": item["translation"]} for item in chosen]
    random.shuffle(right_cards)

    return render(request, "practice_pairs.html", {
        "copy": drill_copy(ui_lang),
        "study_lang": study_lang,
        "level": level,
        "levels": levels,
        "left_cards": left_cards,
        "right_cards": right_cards,
        "total_pairs": len(chosen),
        "practice_url": reverse("practice-hub"),
        "navigation_section_override": "practice",
    })


@never_cache
@require_browser_user
@require_safe
def practice_shadowing_view(request):
    study_lang = active_code(request.supabase_user)
    ui_lang = interface_language()
    level, levels = _selected_level(request, study_lang)
    if study_lang == "es":
        pool = _spanish_shadowing_pool(level, ui_lang)
    else:
        pool = [item for item in _polish_flashcard_pool(level, ui_lang) if item.get("audio_normal")]

    sample_size = min(8, len(pool))
    chosen = random.sample(pool, sample_size) if sample_size else []
    return render(request, "practice_shadowing.html", {
        "copy": drill_copy(ui_lang),
        "study_lang": study_lang,
        "level": level,
        "levels": levels,
        "items": chosen,
        "items_json": json.dumps(chosen, ensure_ascii=False),
        "practice_url": reverse("practice-hub"),
        "navigation_section_override": "practice",
    })
