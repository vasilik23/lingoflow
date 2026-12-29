"""Web course package with a backward-compatible first-level native projection.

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
from polskiflow.domain.dialogue_flow import dialogue_turn
from polskiflow.domain.lesson_continuation import continuation, material
from polskiflow.domain.phrase_order import InvalidPhraseOrder, grade_phrase_order
from polskiflow.domain.today_activity import lesson_activity
from polskiflow.domain.unified_catalog import CatalogError, CourseCatalog, INTERFACE_LOCALES

_STORAGE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_COURSE_ID = re.compile(r"[a-z]{2,3}(?:-[a-z0-9]{2,8}){0,2}")
PACKAGE_COURSES = {}
WEB_ANSWER_LIMIT = 160
WEB_DIALOGUE_LIMIT = 8


def _translation(value):
    return isinstance(value, dict) and set(value) == set(INTERFACE_LOCALES) and all(
        isinstance(text, str) and text.strip() for text in value.values()
    )


def _localized(value):
    locale = (get_language() or "ru").split("-", 1)[0].lower()
    return value.get(locale, value["ru"])


class PackageCourse:
    def __init__(self, value):
        if (not isinstance(value, dict) or not {"catalog", "choices"} <= value.keys()
                or set(value) - {"catalog", "choices", "web_text", "web_order", "web_dialogue"}):
            raise CatalogError("Runtime package requires a catalogue and choice content")
        self.catalog = CourseCatalog(value["catalog"])
        catalogue = self.catalog.as_dict()
        self.id = self.catalog.course_id
        self.title = catalogue["title"]
        self.learning_language = catalogue["learning_language"]
        if self.id.split("-", 1)[0] in {"pl", "es"} or not _COURSE_ID.fullmatch(self.id):
            raise CatalogError("Runtime package requires a distinct course ID supported by the study store")
        levels = catalogue["levels"]
        # The public native v1 profile describes one level. Keep its projection
        # on the initial level, while the web can display the complete package.
        self.level = levels[0]["id"]
        self.web_levels = tuple(level["id"] for level in levels)
        activity_ids = (item["activity_id"] for level in levels for topic in level["topics"]
                        for item in topic["activities"])
        self.activities = {activity_id: self.catalog.activity(activity_id) for activity_id in activity_ids}
        activities = self.activities.values()
        sources = {item["source_id"] for item in activities}
        if (len(sources) != len(activities)
                or any(not _STORAGE_ID.fullmatch(item["activity_id"]) for item in activities)):
            raise CatalogError("Runtime activities require unique source IDs and compatible storage IDs")
        choices, web_text = value["choices"], value.get("web_text", {})
        web_order = value.get("web_order", {})
        web_dialogue = value.get("web_dialogue", {})
        groups = (choices, web_text, web_order, web_dialogue)
        if not all(isinstance(group, dict) for group in groups) or not choices:
            raise CatalogError("Runtime package requires choice content")
        declared = set().union(*groups)
        if declared != sources or sum(map(len, groups)) != len(declared):
            raise CatalogError("Choice and web content must match distinct catalogue source IDs")
        self._native_ids = tuple(
            item["activity_id"] for item in activities
            if item["level"] == self.level and item["source_id"] in choices
        )
        if not self._native_ids:
            raise CatalogError("Runtime package requires choice content in its initial level")
        for item in activities:
            source, kind = item["source_id"], item["kind"]
            quiz = kind == "lesson" and item["mode"] == "quiz"
            if source in choices and quiz:
                continue
            if source in web_text and (quiz or kind in {"reading", "listening_gap"}):
                self._validate_web_text(web_text[source], kind=kind)
            elif source in web_order and kind == "phrase_builder":
                self._validate_order(web_order[source])
            elif source in web_dialogue and kind == "roleplay":
                self._validate_dialogue(web_dialogue[source])
            else:
                raise CatalogError("Unsupported runtime activity format")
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
        self._choices = choices
        self._web_text = web_text
        self._web_order = web_order
        self._web_dialogue = web_dialogue

    @staticmethod
    def _validate_web_text(content, *, kind):
        fields = {"prompt", "answers", "explanation"}
        has_reading = kind == "reading" or (
            kind == "lesson" and isinstance(content, dict) and "paragraphs" in content
        )
        if has_reading:
            fields.add("paragraphs")
        elif kind == "listening_gap":
            fields.update(("gap", "retry"))

        if (not isinstance(content, dict) or set(content) != fields
                or not _translation(content["prompt"]) or not _translation(content["explanation"])):
            raise CatalogError("Web text requires translated prompt and explanation")
        answers = content["answers"]
        if (not isinstance(answers, list) or not 1 <= len(answers) <= 8
                or any(not isinstance(text, str) or not text.strip() or len(text) > WEB_ANSWER_LIMIT
                       for text in answers)):
            raise CatalogError("Web text requires one to eight short accepted answers")
        if has_reading:
            paragraphs = content["paragraphs"]
            if (not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= 10
                    or any(not isinstance(text, str) or not text.strip() or len(text) > 1500
                           for text in paragraphs)):
                raise CatalogError("Reading requires one to ten nonempty paragraphs")

        if kind == "listening_gap":
            gap = content["gap"]
            if (not isinstance(gap, list) or len(gap) != 2 or not all(
                    isinstance(piece, str) and len(piece) <= 160 for piece in gap
                ) or not any(piece.strip() for piece in gap) or not _translation(content["retry"])):
                raise CatalogError("Listening requires a sentence gap and translated retry hint")

    @staticmethod
    def _validate_order(content):
        if (not isinstance(content, dict)
                or set(content) != {"prompt", "parts", "order", "explanation", "retry"}
                or not all(_translation(content[field]) for field in ("prompt", "explanation", "retry"))):
            raise CatalogError("Phrase builder requires parts, order and translated feedback")
        parts, order = content["parts"], content["order"]
        if (not isinstance(parts, list) or not 2 <= len(parts) <= 8
                or any(not isinstance(part, str) or not part.strip() or len(part) > 80 for part in parts)):
            raise CatalogError("Phrase builder requires two to eight short parts")
        try:
            grade_phrase_order(parts, order, "")
        except InvalidPhraseOrder as exc:
            raise CatalogError("Phrase order must use each part exactly once") from exc
        if grade_phrase_order(parts, list(range(len(parts))), " ".join(parts[i] for i in order)):
            raise CatalogError("Phrase builder parts must be displayed out of order")

    @staticmethod
    def _validate_dialogue(flow):
        def short_line(text):
            return isinstance(text, str) and text.strip() and len(text) <= 240

        if (not isinstance(flow, dict) or set(flow) != {"prompt", "nodes", "results"}
                or not _translation(flow["prompt"])):
            raise CatalogError("Dialogue requires a translated prompt, nodes and results")
        nodes, results = flow["nodes"], flow["results"]
        if (not isinstance(nodes, dict) or not 1 <= len(nodes) <= 32 or "start" not in nodes
                or not isinstance(results, dict) or set(results) != {"success", "miss"}
                or not all(_translation(text) for text in results.values())):
            raise CatalogError("Dialogue requires a start and translated success and retry feedback")
        for node in nodes.values():
            if (not isinstance(node, dict) or set(node) not in ({"line", "choices"}, {"line", "choices", "result"})
                    or not short_line(node["line"]) or not isinstance(node["choices"], list)):
                raise CatalogError("Dialogue node requires a line and choices")
            if "result" in node:
                if node["result"] not in ("success", "miss") or node["choices"]:
                    raise CatalogError("Dialogue result must end the branch")
                continue
            if (not 2 <= len(node["choices"]) <= 5 or any(
                    not isinstance(choice, dict) or set(choice) != {"label", "target"}
                    or not short_line(choice["label"]) or not isinstance(choice["target"], str)
                    or choice["target"] not in nodes for choice in node["choices"])):
                raise CatalogError("Dialogue turns require two to five choices with known targets")

        seen, endings = set(), set()
        def visit(key, path):
            if key in path or len(path) > WEB_DIALOGUE_LIMIT:
                raise CatalogError("Dialogue must terminate within the turn limit")
            seen.add(key)
            node = nodes[key]
            if "result" in node:
                endings.add(node["result"])
                return
            for choice in node["choices"]:
                visit(choice["target"], path | {key})

        visit("start", set())
        if set(nodes) != seen or endings != set(results):
            raise CatalogError("Dialogue needs reachable success and retry branches")

    def web_dialogue(self, activity_id, path):
        flow = self._web_dialogue[self.activities[activity_id]["source_id"]]
        outcome = dialogue_turn(flow, path)
        outcome["explanation"] = _localized(outcome["explanation"]) if outcome["explanation"] else ""
        return outcome

    def supports_native(self, activity_id):
        return activity_id in self._native_ids

    def is_web_reading(self, activity_id):
        """Recognize standalone readings and text-based lessons without exposing answers."""
        source = self.activities[activity_id]["source_id"]
        return bool(self._web_text.get(source, {}).get("paragraphs"))

    def web_question(self, activity_id):
        activity = self.activities[activity_id]
        source = activity["source_id"]
        dialogue = self._web_dialogue.get(source)
        if dialogue is not None:
            return {"prompt": _localized(dialogue["prompt"]), "dialogue": True}
        ordering = self._web_order.get(source)
        if ordering is not None:
            return {"prompt": _localized(ordering["prompt"]), "parts": tuple(ordering["parts"])}
        item = self._web_text.get(source)
        if item is None:
            return self.question(activity_id)
        question = {
            "prompt": _localized(item["prompt"]), "typed": True,
            "paragraphs": tuple(item.get("paragraphs", ())), "max_length": WEB_ANSWER_LIMIT,
        }
        if activity.get("audio"):
            question["audio"] = dict(activity["audio"])
        if activity["kind"] == "listening_gap":
            question["gap"] = tuple(item["gap"])
        return question

    def evaluate_web(self, activity_id, payload):
        source = self.activities[activity_id]["source_id"]
        ordering = self._web_order.get(source)
        item = self._web_text.get(source)
        if ordering is not None:
            if set(payload) != {"token_order"}:
                raise InvalidChoice("invalid_token_order")
            parts = ordering["parts"]
            try:
                correct = grade_phrase_order(parts, payload["token_order"],
                                             " ".join(parts[index] for index in ordering["order"]))
            except InvalidPhraseOrder as exc:
                raise InvalidChoice("invalid_token_order") from exc
            item = ordering
        elif item is not None:
            answer = payload.get("answer")
            if (set(payload) != {"answer"} or not isinstance(answer, str) or not answer.strip()
                    or len(answer) > WEB_ANSWER_LIMIT):
                raise InvalidChoice("invalid_text_answer")
            correct = self.catalog.rules.accepts_text(answer, *item["answers"])
        else:
            return self.evaluate(activity_id, payload)
        return {
            "activity": lesson_activity(self.id, activity_id),
            "correct": correct,
            "explanation": _localized(item["explanation"] if correct else item.get("retry", item["explanation"])),
        }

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

    def completed(self, rows, *, web=False):
        eligible = self.activities if web else self._native_ids
        return {key for key, row in rows.items() if key in eligible and row.completed_on is not None}

    def next_id(self, done, after=None, *, web=False):
        ordered = tuple(self.activities) if web else self._native_ids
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
    if course_id == "en":
        from polskiflow.english_course import english_course, english_course_enabled

        if english_course_enabled():
            return english_course()
    return available_packages().get(course_id)


def package_course_metadata():
    rows = [{"course_id": course.id, "title": course.localized_title, "level": course.level}
            for course in available_packages().values()]
    return {"package_courses": rows} if rows else {}
