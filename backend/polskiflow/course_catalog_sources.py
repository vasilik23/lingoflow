"""Adapt legacy PL and ES sources to the same catalog without changing their IDs."""

from django.utils.translation import override

from polskiflow.domain.unified_catalog import CourseCatalog, INTERFACE_LOCALES, LEVELS, SCHEMA_VERSION

_TITLES = {
    "pl": {"ru": "Польский", "pl": "Polski", "en": "Polish"},
    "es": {"ru": "Испанский", "pl": "Hiszpański", "en": "Spanish"},
}
_LIBRARY = {"ru": "Чтение", "pl": "Czytanie", "en": "Reading"}


def _localized(text):
    from polskiflow.learning.templatetags.ui import ui_text

    result = {}
    for locale in INTERFACE_LOCALES:
        with override(locale):
            result[locale] = ui_text(text)
    return result


def _entry(activity_id, source_id, kind, title, **fields):
    return {"activity_id": activity_id, "source_id": source_id, "kind": kind, "title": title, **fields}


def _polish_topics():
    from polskiflow.content import public_course_catalog, reading_texts
    from polskiflow.domain.library_audio import manifest

    by_key = {}
    for level in public_course_catalog():
        for topic in level["topics"]:
            by_key[(level["level"], topic["id"])] = {
                "id": topic["id"],
                "title": _localized(topic["title"]),
                "activities": [
                    _entry(lesson["id"], lesson["id"], "lesson", _localized(lesson["title"]), mode=lesson["kind"])
                    for lesson in topic["lessons"]
                ],
            }

    for reading in reading_texts():
        # A reading retains its actual CEFR level even when the linked lesson is at another level.
        key = (reading["level"], reading["topic_id"])
        topic = by_key.get(key)
        if topic is None:
            topic = by_key.setdefault((reading["level"], "reading-library"), {
                "id": "reading-library", "title": _LIBRARY, "activities": [],
            })
        reading_id = f"reading-{reading['id']}"
        clip = manifest().get(f"{reading_id}-full")
        topic["activities"].append(_entry(
            reading_id, reading["id"], "reading", _localized(reading["title"]),
            **({"audio": {"normal": clip["path"]}} if clip else {}),
        ))
        for activity in topic["activities"]:
            if activity["kind"] == "lesson":
                activity.setdefault("related", []).append(reading_id)
    return by_key


def _spanish_topics():
    from polskiflow.spanish_interactive import KINDS, interactive_storage_key
    from polskiflow.spanish_lessons import LESSONS
    from polskiflow.spanish_reading import READINGS, READING_BY_MISSION, _reading_audio_manifest

    by_key = {}
    for mission in LESSONS:
        names = {locale: mission.copy[locale][0] for locale in INTERFACE_LOCALES}
        base = f"polskiflow/audio/spanish/{mission.id}"
        audio = {
            "normal": f"{base}-normal.mp3", "slow": f"{base}-slow.mp3",
            "phrase_normal": f"{base}-phrase-normal.mp3", "phrase_slow": f"{base}-phrase-slow.mp3",
        }
        related = []
        lesson = _entry(mission.id, mission.id, "lesson", names, mode="mission", audio=audio, related=related)
        topic = {"id": mission.id, "title": names, "activities": [lesson]}
        for kind, _, context in KINDS:
            if not context(mission):
                continue
            drill_id = interactive_storage_key(mission.id, kind)
            topic["activities"].append(_entry(
                drill_id, drill_id, kind, names, lesson_id=mission.id,
                **({"audio": {"normal": audio["phrase_normal"], "slow": audio["phrase_slow"]}}
                   if kind == "listening_gap" else {}),
            ))
            related.append(drill_id)
        by_key[(mission.level, mission.id)] = topic

    for reading in READINGS:
        reading_id = f"reading-{reading.id}"
        audio = {
            speed: f"polskiflow/audio/spanish/reading/{clip['file']}"
            for speed, clip in _reading_audio_manifest().get(reading.id, {}).get("clips", {}).items()
        }
        by_key.setdefault((reading.level, "reading-library"), {
            "id": "reading-library", "title": _LIBRARY, "activities": [],
        })["activities"].append(_entry(reading_id, reading.id, "reading", reading.titles, audio=audio))

    missions = {item["id"]: item["activities"][0] for item in by_key.values() if item["id"] != "reading-library"}
    for lesson_id, reading_id in READING_BY_MISSION.items():
        missions[lesson_id]["related"].append(f"reading-{reading_id}")
    return by_key


def load_existing_catalog(course_id):
    """Return a course-scoped index, preserving the IDs used by existing clients."""

    from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course

    if course_id == ITALIAN_PILOT_ID:
        return italian_pilot_course().catalog
    collect = {"pl": _polish_topics, "es": _spanish_topics}.get(course_id)
    if collect is None:
        return None
    topics = collect()
    levels = []
    for level in LEVELS:
        group = [topic for (cefr, _), topic in topics.items() if cefr == level]
        if group:
            levels.append({"id": level, "topics": group})
    return CourseCatalog({
        "schema_version": SCHEMA_VERSION, "course_id": course_id, "learning_language": course_id,
        "title": _TITLES[course_id], "levels": levels,
    })
