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


def search_learning_catalog(query: str, limit: int = 12) -> dict:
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

    topics = [
        {
            "id": topic.id,
            "title": topic.title,
            "description": topic.description,
            "emoji": topic.emoji or "◫",
            "level": topic.course.level,
        }
        for topic in Topic.objects.filter(lookup, is_active=True, course__is_active=True)
        .select_related("course")
        .order_by("course__position", "position", "id")[:limit]
    ]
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
        for lesson in Lesson.objects.filter(
            lesson_lookup,
            is_active=True,
            topic__is_active=True,
            topic__course__is_active=True,
        )
        .select_related("topic__course")
        .order_by("topic__course__position", "topic__position", "position", "id")[:limit]
    ]
    readings = [
        {
            "id": reading.id,
            "title": reading.title,
            "description": reading.description,
            "emoji": reading.emoji or "▤",
            "level": reading.level,
            "minutes": reading.minutes,
        }
        for reading in ReadingText.objects.filter(lookup, is_active=True)
        .order_by("level", "position", "id")[:limit]
    ]
    return {
        "query": query,
        "topics": topics,
        "lessons": lessons,
        "readings": readings,
        "total": len(topics) + len(lessons) + len(readings),
    }


def _fold(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char))


def _matches(query, *parts):
    return any(query in _fold(part) for part in parts)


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
        groups = [("lessons", lessons), ("readings", readings)]
    else:
        from polskiflow.italian_pilot import ITALIAN_PILOT_ID, italian_pilot_course
        from polskiflow.package_courses import registered_package

        pilot = course_code == ITALIAN_PILOT_ID
        course = italian_pilot_course() if pilot else registered_package(course_code)
        if not course:
            return result
        activities = []
        for activity_id in course.activities:
            title = course.title_for(activity_id)
            if _matches(folded, title):
                url = (reverse("italian-pilot-activity", args=[activity_id]) if pilot
                       else reverse("package-course-lesson", args=[course_code, activity_id]))
                activities.append({"level": course.activities[activity_id]["level"], "title": title, "url": url})
                if len(activities) == limit:
                    break
        groups = [("activities", activities)]

    result["groups"] = [{"kind": kind, "items": items} for kind, items in groups if items]
    for group in result["groups"]:
        if group["kind"] == "activities":
            group["label"] = {"ru": "Задания", "pl": "Zadania", "en": "Activities"}.get(lang, "Задания")
    result["total"] = sum(len(items) for _, items in groups)
    return result
