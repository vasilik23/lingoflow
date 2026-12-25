"""Version 1 of the course catalog. No Django, client, or progress dependencies."""

import json
import re
from copy import deepcopy
from pathlib import Path

from polskiflow.domain.course_rules import CourseRules

SCHEMA_VERSION = 1
INTERFACE_LOCALES = ("ru", "pl", "en")
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
LESSON_MODES = {"words", "review", "grammar", "quiz", "mission"}
ACTIVITY_KINDS = {"lesson", "reading", "phrase_builder", "listening_gap", "roleplay"}
_AUDIO_VARIANTS = {"normal", "slow", "phrase_normal", "phrase_slow"}
_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}\Z")
_LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*\Z")
_AUDIO = re.compile(r"polskiflow/audio/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_.-]+\.(?:mp3|m4a|aac|ogg|wav)\Z")


class CatalogError(ValueError):
    """The package cannot be loaded without fixing its content."""


def _check(condition, path, message):
    if not condition:
        raise CatalogError(f"{path}: {message}")


def _mapping(value, path, required, optional=()):
    _check(isinstance(value, dict), path, "expected an object")
    missing, extra = set(required) - value.keys(), value.keys() - set(required) - set(optional)
    _check(not missing and not extra, path, f"missing fields {sorted(missing)}; unknown fields {sorted(extra)}")


def _list(value, path, *, nonempty=False):
    _check(isinstance(value, list) and (value or not nonempty), path, "expected a non-empty list" if nonempty else "expected a list")


def _id(value, path):
    _check(isinstance(value, str) and _ID.fullmatch(value), path, "invalid identifier")


def _title(value, path):
    _mapping(value, path, INTERFACE_LOCALES)
    for locale, title in value.items():
        _check(isinstance(title, str) and title.strip(), f"{path}.{locale}", "translation is required")


class CourseCatalog:
    """Validated snapshot; callers look up activities inside a single course."""

    def __init__(self, package):
        _mapping(package, "catalog", ("schema_version", "course_id", "learning_language", "title", "levels"), ("rules",))
        _check(type(package["schema_version"]) is int and package["schema_version"] == SCHEMA_VERSION,
               "catalog.schema_version", "unsupported version")
        _id(package["course_id"], "catalog.course_id")
        language = package["learning_language"]
        _check(isinstance(language, str) and _LANGUAGE.fullmatch(language),
               "catalog.learning_language", "invalid learning language")
        try:
            self.rules = CourseRules.from_catalog(language, package.get("rules", {}))
        except ValueError as exc:
            raise CatalogError(f"catalog.rules: {exc}") from exc
        _title(package["title"], "catalog.title")
        _list(package["levels"], "catalog.levels", nonempty=True)
        self._package = deepcopy(package)
        self._activities = {}
        seen_levels = set()
        for level in self._package["levels"]:
            _mapping(level, "level", ("id", "topics"))
            level_id = level["id"]
            _check(level_id in LEVELS and level_id not in seen_levels, "level.id", "invalid or duplicate level")
            seen_levels.add(level_id)
            _list(level["topics"], f"{level_id}.topics", nonempty=True)
            seen_topics = set()
            for topic in level["topics"]:
                _mapping(topic, f"{level_id}.topic", ("id", "title", "activities"), optional=("goal",))
                topic_id = topic["id"]
                path = f"{level_id}.{topic_id}"
                _id(topic_id, f"{path}.id")
                _check(topic_id not in seen_topics, path, "duplicate topic in level")
                seen_topics.add(topic_id)
                _title(topic["title"], f"{path}.title")
                if "goal" in topic:
                    _title(topic["goal"], f"{path}.goal")
                _list(topic["activities"], f"{path}.activities", nonempty=True)
                for activity in topic["activities"]:
                    self._add_activity(activity, path, level_id, topic_id)

        for activity in self._activities.values():
            path = activity["activity_id"]
            for linked in activity.get("related", []):
                _check(linked in self._activities and linked != path, path, f"invalid related activity {linked!r}")
            parent = activity.get("lesson_id")
            if parent is not None:
                lesson = self._activities.get(parent)
                _check(lesson and lesson["kind"] == "lesson" and lesson["level"] == activity["level"]
                       and lesson["topic_id"] == activity["topic_id"], path, "invalid parent lesson")

    def _add_activity(self, activity, path, level, topic):
        _mapping(activity, path, ("activity_id", "kind", "title", "source_id"),
                 ("mode", "lesson_id", "audio", "related"))
        path = f"{path}.{activity['activity_id']}"
        activity_id, kind = activity["activity_id"], activity["kind"]
        _id(activity_id, path)
        _id(activity["source_id"], f"{path}.source_id")
        _check(isinstance(kind, str) and kind in ACTIVITY_KINDS, path, "unknown activity kind")
        _check(activity_id not in self._activities, path, "duplicate activity in course")
        _title(activity["title"], f"{path}.title")
        mode = activity.get("mode")
        if kind == "lesson":
            _check(isinstance(mode, str) and mode in LESSON_MODES, path, "lesson mode is required")
        else:
            _check("mode" not in activity, path, "only lessons have a mode")
        if kind in {"phrase_builder", "listening_gap", "roleplay"}:
            _id(activity.get("lesson_id"), f"{path}.lesson_id")
        else:
            _check("lesson_id" not in activity, path, "only drills have a parent lesson")

        audio = activity.get("audio", {})
        _check(isinstance(audio, dict), path, "audio must be an object")
        for variant, asset in audio.items():
            _check(variant in _AUDIO_VARIANTS and isinstance(asset, str) and _AUDIO.fullmatch(asset),
                   f"{path}.audio.{variant}", "invalid audio variant or static asset path")
        for standard, slower in (("normal", "slow"), ("phrase_normal", "phrase_slow")):
            _check(slower not in audio or standard in audio, path, f"{slower} requires {standard}")
        if kind == "listening_gap":
            _check("normal" in audio, path, "listening gap requires normal audio")
        links = activity.get("related", [])
        _list(links, f"{path}.related")
        for link in links:
            _id(link, f"{path}.related")
        _check(len(set(links)) == len(links), path, "duplicate related activity")
        self._activities[activity_id] = {**activity, "level": level, "topic_id": topic}

    @property
    def course_id(self):
        return self._package["course_id"]

    def as_dict(self):
        return deepcopy(self._package)

    def activity(self, activity_id):
        found = self._activities.get(activity_id)
        return {"course_id": self.course_id, **deepcopy(found)} if found is not None else None


def load_catalog_package(path: Path) -> CourseCatalog:
    """Load a versioned UTF-8 JSON package, e.g. for a future course."""

    def unique_fields(pairs):
        values = {}
        for key, value in pairs:
            _check(key not in values, str(path), f"duplicate object field {key!r}")
            values[key] = value
        return values

    try:
        payload = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except CatalogError:
        raise
    except (OSError, ValueError) as error:
        raise CatalogError(f"{path}: {error}") from error
    return CourseCatalog(payload)
