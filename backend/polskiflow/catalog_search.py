"""Bounded public-content search for the authenticated web application."""

import json
import unicodedata
from pathlib import Path

from django.db.models import Q
from django.urls import reverse
from django.utils.translation import gettext, get_language

from polskiflow.learning.models import Lesson, ReadingText, Topic


LESSON_KIND_LABELS = {
    "words": "Слова",
    "grammar": "Грамматика",
    "review": "Повторение",
    "quiz": "Тест",
    "reading-check": "Чтение",
}
CATALOG_MESSAGE_IDS = json.loads((Path(__file__).resolve().parent / "localization/catalog_messages.json").read_text())


def _query_text(query):
    return " ".join(query.split())[:80]


def search_learning_catalog(
    query: str, limit: int = 12, *, preferred_level: str = "", level_filter: str = ""
) -> dict:
    """Search active public metadata only; no learner-owned data is queried."""
    query = _query_text(query)
    if len(query) < 2:
        return {"query": query, "topics": [], "lessons": [], "readings": [], "total": 0}
    # SQLite's case-insensitive lookup only folds ASCII. Including the common
    # sentence-case variant keeps local development and tests useful for
    # Cyrillic queries while PostgreSQL continues to use its native ILIKE.
    variants = tuple(dict.fromkeys((query, query[:1].upper() + query[1:])))
    lookup = Q()
    lesson_lookup = Q()
    for variant in variants:
        lookup |= Q(title__icontains=variant) | Q(description__icontains=variant)
        lesson_lookup |= (
            Q(title__icontains=variant)
            | Q(plan_title__icontains=variant)
            | Q(description__icontains=variant)
        )
    if get_language() in {"pl", "en"}:
        localized_matches = [message for message in CATALOG_MESSAGE_IDS if query.casefold() in gettext(message).casefold()]
        lookup |= Q(title__in=localized_matches) | Q(description__in=localized_matches)
        lesson_lookup |= Q(title__in=localized_matches) | Q(plan_title__in=localized_matches) | Q(description__in=localized_matches)

    valid_levels = {"A1", "A2", "B1", "B2", "C1", "C2"}
    active_filter = level_filter if level_filter in valid_levels else ""
    fetch_limit = limit if active_filter else limit * 3

    topic_qs = Topic.objects.filter(lookup, is_active=True, course__is_active=True).select_related("course")
    if active_filter:
        topic_qs = topic_qs.filter(course__level=active_filter)
    topics = [
        {
            "id": topic.id,
            "title": topic.title,
            "description": topic.description,
            "emoji": topic.emoji or "◫",
            "level": topic.course.level,
        }
        for topic in topic_qs.order_by("course__position", "position", "id")[:fetch_limit]
    ]
    lesson_qs = Lesson.objects.filter(
        lesson_lookup,
        is_active=True,
        topic__is_active=True,
        topic__course__is_active=True,
    ).select_related("topic__course")
    if active_filter:
        lesson_qs = lesson_qs.filter(topic__course__level=active_filter)
    lessons = [
        {
            "id": lesson.id,
            "title": lesson.plan_title,
            "description": lesson.description,
            "emoji": lesson.emoji or "✓",
            "level": lesson.topic.course.level,
            "kind_label": LESSON_KIND_LABELS.get(lesson.kind, "Урок"),
            "minutes": lesson.minutes,
        }
        for lesson in lesson_qs.order_by("topic__course__position", "topic__position", "position", "id")[:fetch_limit]
    ]
    reading_qs = ReadingText.objects.filter(lookup, is_active=True)
    if active_filter:
        reading_qs = reading_qs.filter(level=active_filter)
    readings = [
        {
            "id": reading.id,
            "title": reading.title,
            "description": reading.description,
            "emoji": reading.emoji or "▤",
            "level": reading.level,
            "minutes": reading.minutes,
        }
        for reading in reading_qs.order_by("level", "position", "id")[:fetch_limit]
    ]
    lang = (get_language() or "ru").split("-", 1)[0].lower()
    words = _search_word_decks("pl", _fold(query), lang, fetch_limit, level_filter=active_filter)
    if not active_filter and preferred_level in valid_levels:
        topics.sort(key=lambda item: 0 if item["level"] == preferred_level else 1)
        lessons.sort(key=lambda item: 0 if item["level"] == preferred_level else 1)
        readings.sort(key=lambda item: 0 if item["level"] == preferred_level else 1)
        words.sort(key=lambda item: 0 if item["level"] == preferred_level else 1)
    topics = topics[:limit]
    lessons = lessons[:limit]
    readings = readings[:limit]
    words = words[:limit]
    return {
        "query": query,
        "topics": topics,
        "lessons": lessons,
        "readings": readings,
        "words": words,
        "total": len(topics) + len(lessons) + len(readings) + len(words),
    }


def _fold(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char))


def _matches(query, *parts):
    return any(query in _fold(part) for part in parts)


def _search_word_decks(course_code, folded_query, lang, limit, *, level_filter=""):
    from polskiflow.word_deck_data import COURSE_COLUMNS, DECKS

    study_col = COURSE_COLUMNS.get(course_code)
    if study_col is None:
        return []
    title_idx = {"ru": 0, "pl": 1, "en": 2}.get(lang, 0)
    ui_col = {"ru": 3, "pl": 0, "en": 4}.get(lang, 3)
    matches = []
    for level, topics in DECKS.items():
        if level_filter and level.upper() != level_filter:
            continue
        for slug, (titles, entries) in topics.items():
            title = titles[title_idx]
            word_hits = [row[study_col] for row in entries if _matches(folded_query, row[study_col], row[ui_col])]
            if _matches(folded_query, title) or word_hits:
                preview = ", ".join(word_hits[:3]) if word_hits else ", ".join(row[study_col] for row in entries[:3])
                matches.append({
                    "level": level.upper(),
                    "title": title,
                    "description": preview,
                    "url": reverse("word-deck", args=(course_code, level, slug)),
                })
                if len(matches) == limit:
                    return matches
    return matches


def search_active_course_catalog(course_code: str, query: str, limit: int = 12) -> dict:
    """Return bounded search groups from already-entitled authored catalogues."""
    query = _query_text(query)
    result = {"query": query, "groups": [], "total": 0}
    folded = _fold(query)
    if len(folded) < 2:
        return result

    lang = (get_language() or "ru").split("-", 1)[0].lower()
    if course_code == "es":
        from polskiflow.spanish_lessons import LESSONS
        from polskiflow.spanish_reading import READINGS

        lessons = []
        for lesson in LESSONS:
            title, summary = lesson.copy.get(lang, lesson.copy["ru"])[:2]
            if _matches(folded, title, summary):
                lessons.append({"level": lesson.level, "title": title, "description": summary,
                                "url": reverse(lesson.route)})
                if len(lessons) == limit:
                    break
        readings = []
        for reading in READINGS:
            title = reading.titles.get(lang, reading.titles["ru"])
            summary = reading.summaries.get(lang, reading.summaries["ru"])
            if _matches(folded, title, summary, reading.title_es):
                readings.append({"level": reading.level, "title": reading.title_es,
                                 "original_language": "es", "description": summary,
                                 "url": reverse("spanish-reading-detail", args=[reading.id])})
                if len(readings) == limit:
                    break
        words = _search_word_decks(course_code, folded, lang, limit)
        groups = [("lessons", lessons), ("readings", readings), ("words", words)]
    else:
        from polskiflow.english_course import ENGLISH_COURSE_ID, english_course, english_course_enabled
        from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course
        from polskiflow.package_courses import registered_package

        pilot = course_code == ITALIAN_PILOT_ID
        if pilot:
            course = italian_pilot_course()
        elif course_code == ENGLISH_COURSE_ID and english_course_enabled():
            course = english_course()
        else:
            course = registered_package(course_code)
        if not course:
            return result
        activities = []
        readings = []
        for activity_id in course.activities:
            title = course.title_for(activity_id)
            if _matches(folded, title):
                url = (reverse("italian-pilot-activity", args=[activity_id]) if pilot
                       else reverse("package-course-lesson", args=[course_code, activity_id]))
                entry = {"level": course.activities[activity_id]["level"], "title": title, "url": url}
                if course.is_web_reading(activity_id):
                    if len(readings) < limit:
                        readings.append(entry)
                elif len(activities) < limit:
                    activities.append(entry)
        words = _search_word_decks(course_code, folded, lang, limit)
        groups = [("activities", activities), ("readings", readings), ("words", words)]

    result["groups"] = [{"kind": kind, "items": items} for kind, items in groups if items]
    for group in result["groups"]:
        if group["kind"] == "activities":
            group["label"] = {"ru": "Задания", "pl": "Zadania", "en": "Activities"}.get(lang, "Задания")
        elif group["kind"] == "words":
            group["label"] = {"ru": "Слова", "pl": "Słowa", "en": "Words"}.get(lang, "Слова")
    result["total"] = sum(len(items) for _, items in groups)
    return result
