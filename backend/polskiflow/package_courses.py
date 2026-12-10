"""One-level, choice-lesson runtime for a registered course data package.

The registry ships empty. A test registers its fixture for just that test;
catalogue files cannot activate a course automatically.
"""
import json
import re
from copy import deepcopy
from pathlib import Path

from django.conf import settings
from django.utils.translation import get_language

from polskiflow.domain.choice_answers import InvalidChoice, grade_choice
from polskiflow.domain.lesson_continuation import continuation, material
from polskiflow.domain.today_activity import lesson_activity
from polskiflow.domain.unified_catalog import CatalogError, CourseCatalog, INTERFACE_LOCALES

_STORAGE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_COURSE_ID = re.compile(r"[a-z]{2,3}(?:-[a-z0-9]{2,8}){0,2}")
PACKAGE_COURSES = {}


def _translation(value):
    return isinstance(value, dict) and set(value) == set(INTERFACE_LOCALES) and all(
        isinstance(text, str) and text.strip() for text in value.values()
    )


def _localized(value):
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    return value.get(locale, value["ru"])


class PackageCourse:
    def __init__(self, value):
        if not isinstance(value, dict) or set(value) != {"catalog", "choices"}:
            raise CatalogError("Runtime package requires a catalogue and choice content")
        self.catalog = CourseCatalog(value["catalog"])
        catalogue = self.catalog.as_dict()
        self.id = self.catalog.course_id
        self.title = catalogue["title"]
        self.learning_language = catalogue["learning_language"]
        if self.id.split("-", 1)[0] in {"pl", "es"} or not _COURSE_ID.fullmatch(self.id):
            raise CatalogError("Runtime package requires a distinct course ID supported by the study store")
        levels = catalogue["levels"]
        if len(levels) != 1:
            raise CatalogError("Runtime package currently supports one level")
        self.level = levels[0]["id"]
        activities = [activity for topic in levels[0]["topics"] for activity in topic["activities"]]
        self.activities = {activity["activity_id"]: activity for activity in activities}
        if any(activity["kind"] != "lesson" or activity["mode"] != "quiz" or
               not _STORAGE_ID.fullmatch(activity["activity_id"]) for activity in activities):
            raise CatalogError("Runtime package currently supports choice lessons with compatible storage IDs")
        choices = value["choices"]
        if not isinstance(choices, dict) or set(choices) != {item["source_id"] for item in activities}:
            raise CatalogError("Choice content must match the catalogue source IDs")
        for choice in choices.values():
            if not isinstance(choice, dict) or set(choice) != {"prompt", "options", "correct_index", "explanation"}:
                raise CatalogError("Choice requires a prompt, choices, correct index and explanation")
            options = choice["options"]
            if (not _translation(choice["prompt"]) or not _translation(choice["explanation"])
                    or not isinstance(options, list) or not 2 <= len(options) <= 8
                    or any(not isinstance(option, str) or not option.strip() for option in options)):
                raise CatalogError("Choice has invalid translations or options")
            try:
                grade_choice(choice["correct_index"], option_count=len(options), correct_index=choice["correct_index"])
            except InvalidChoice as exc:
                raise CatalogError("Choice has an invalid correct index") from exc
        self._choices = deepcopy(choices)

    @property
    def localized_title(self):
        return _localized(self.title)

    def title_for(self, activity_id):
        return _localized(self.activities[activity_id]["title"])

    def question(self, activity_id):
        choice = self._choices[self.activities[activity_id]["source_id"]]
        return {"prompt": _localized(choice["prompt"]), "options": list(choice["options"])}

    def evaluate(self, activity_id, payload):
        if (set(payload) != {"position", "selected_index"} or type(payload["position"]) is not int
                or payload["position"] != 0):
            raise InvalidChoice("invalid_payload")
        choice = self._choices[self.activities[activity_id]["source_id"]]
        correct = grade_choice(payload["selected_index"], option_count=len(choice["options"]),
                               correct_index=choice["correct_index"])
        return {
            "activity": lesson_activity(self.id, activity_id),
            "correct": correct, "correct_index": choice["correct_index"],
            "explanation": _localized(choice["explanation"]),
        }

    def completed(self, rows):
        return {key for key, row in rows.items() if key in self.activities and row.completed_on is not None}

    def next_id(self, done, after=None):
        ordered = tuple(self.activities)
        if after is not None:
            current = ordered.index(after)
            ordered = ordered[current + 1:] + ordered[:current]
        return next((key for key in ordered if key not in done), None)

    def next_step(self, activity_id, done):
        completed = activity_id in done
        next_id = self.next_id(done, after=activity_id) if completed else None
        return continuation(
            self.id, activity_id, completed=completed,
            next_material=material(self.id, next_id, "lesson", self.title_for(next_id)) if next_id else None,
        )


def load_package_course(path: Path):
    def unique_fields(pairs):
        values = {}
        for key, value in pairs:
            if key in values:
                raise CatalogError(f"Duplicate package field: {key}")
            values[key] = value
        return values

    try:
        return PackageCourse(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields))
    except CatalogError:
        raise
    except (OSError, ValueError) as exc:
        raise CatalogError(str(exc)) from exc


def available_packages():
    return PACKAGE_COURSES if settings.STUDY_LANGUAGE_SWITCH_ENABLED else {}


def registered_package(course_id):
    return available_packages().get(course_id)


def package_course_metadata():
    rows = [{"course_id": course.id, "title": course.localized_title, "level": course.level}
            for course in available_packages().values()]
    return {"package_courses": rows} if rows else {}
