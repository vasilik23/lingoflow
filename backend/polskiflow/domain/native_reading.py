"""Stable reading-library payloads for separate clients."""

from django.utils import translation

from polskiflow.domain.library_audio import audio_url as reading_audio_url
from polskiflow.learning.templatetags.ui import learning_text, ui_text

READING_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
SOURCE_FIELDS = ("origin", "title", "url", "author", "license", "verified_at")


def filter_native_readings(texts: list[dict], *, level: str, query: str) -> list[dict]:
    needle = query.strip().casefold()
    return [
        text for text in texts
        if (not level or text.get("level") == level)
        and (not needle or needle in f"{text.get('title', '')} {text.get('description', '')}".casefold())
    ]


def _translate_en(value: str, *, learning: bool = False) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    with translation.override("en"):
        translated = learning_text(value) if learning else ui_text(value)
    if isinstance(translated, str) and translated and translated != value:
        return translated
    return None


def _serialize_self_check(metadata: dict) -> list[dict]:
    raw = metadata.get("self_check")
    if not isinstance(raw, list):
        return []
    items = []
    for item in raw[:5]:
        if (
            isinstance(item, dict)
            and isinstance(item.get("question"), str)
            and item["question"].strip()
            and isinstance(item.get("answer"), str)
            and item["answer"].strip()
        ):
            items.append(
                {
                    "question": item["question"].strip(),
                    "answer": item["answer"].strip(),
                }
            )
    return items


def serialize_reading_detail(text, *, saved: bool) -> dict:
    metadata = text.source_metadata if isinstance(text.source_metadata, dict) else {}
    comprehension_id = metadata.get("comprehension_lesson_id")
    paragraphs = [item for item in text.paragraphs if isinstance(item, str)]
    title_en = _translate_en(text.title, learning=True) or _translate_en(text.title)
    description_en = _translate_en(text.description, learning=True) or _translate_en(text.description)
    en_translation = {}
    if title_en:
        en_translation["title"] = title_en
    if description_en:
        en_translation["description"] = description_en
    return {
        "id": text.id,
        "title": text.title,
        "description": text.description,
        "level": text.level if text.level in READING_LEVELS else "A1",
        "minutes": text.minutes,
        "emoji": text.emoji,
        "topic_id": text.topic_id,
        "paragraphs": paragraphs,
        "audio_url": reading_audio_url(f"reading-{text.id}", " ".join(paragraphs)),
        "self_check": _serialize_self_check(metadata),
        "translations": {"en": en_translation} if en_translation else {},
        "glossary": _serialize_glossary(text.glossary),
        "saved": saved,
        "comprehension_lesson_id": comprehension_id if isinstance(comprehension_id, str) and comprehension_id else None,
        "source": {key: metadata[key] for key in SOURCE_FIELDS if isinstance(metadata.get(key), str) and metadata[key]},
    }


def resolve_glossary_entry(glossary, surface: str) -> dict | None:
    """Resolve one surface form to canonical lemma and translation."""
    if not isinstance(surface, str):
        return None
    needle = surface.strip().casefold()
    if not needle:
        return None
    for item in _serialize_glossary(glossary):
        if item["surface"].strip().casefold() == needle:
            return item
    return None


def _serialize_glossary(glossary) -> list[dict]:
    if not isinstance(glossary, dict):
        return []
    result = []
    for surface, entry in glossary.items():
        if not isinstance(surface, str) or not surface:
            continue
        if isinstance(entry, str):
            row = {"surface": surface, "lemma": surface, "translation": entry, "part_of_speech": ""}
            en = _translate_en(entry, learning=True)
            if en:
                row["translation_en"] = en
            result.append(row)
        elif isinstance(entry, dict) and isinstance(entry.get("translation"), str):
            row = {
                "surface": surface,
                "lemma": entry.get("lemma") if isinstance(entry.get("lemma"), str) and entry["lemma"] else surface,
                "translation": entry["translation"],
                "part_of_speech": entry.get("part_of_speech") if isinstance(entry.get("part_of_speech"), str) else "",
            }
            en = _translate_en(entry["translation"], learning=True)
            if en:
                row["translation_en"] = en
            result.append(row)
    return result
