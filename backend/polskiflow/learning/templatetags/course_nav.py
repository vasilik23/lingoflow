"""One renderer for Learn tabs; each course only declares its destinations."""

from dataclasses import dataclass
from urllib.parse import urlencode

from django import template
from django.urls import reverse
from django.utils.translation import get_language, gettext_lazy as _

from polskiflow.spanish_level import SPANISH_LEVELS

register = template.Library()


@dataclass(frozen=True)
class Tab:
    key: str
    route: str
    icon: str
    label: object
    keep_level: bool = False
    legacy_marker: str = ""


@dataclass(frozen=True)
class CourseTabs:
    tabs: tuple[Tab, ...]
    levels: tuple[str, ...] = ()
    layout: str = "wrap"
    legacy_class: str = ""


READING = {"ru": "Чтение", "pl": "Czytanie", "en": "Reading"}
DIAGNOSTIC = {"ru": "Уровень", "pl": "Poziom", "en": "Level check"}
SKILLS = {"ru": "Навыки", "pl": "Umiejętności", "en": "Skills"}
SAVED = {"ru": "Сохранённое", "pl": "Zapisane", "en": "Saved"}

COURSE_TABS = {
    "pl": CourseTabs((
        Tab("course", "course", "book", _("Курс")),
        Tab("reading", "reading-library", "reading", READING),
        Tab("dictionary", "dictionary", "words", _("Словарь")),
        Tab("materials", "learning-space", "bookmark", _("Мои материалы")),
    )),
    "it-pilot": CourseTabs((
        Tab("course", "learn-hub", "book", _("Курс")),
        Tab("reading", "italian-pilot-reading", "reading", READING),
        Tab("diagnostic", "italian-diagnostic", "target", DIAGNOSTIC),
        Tab("skills", "course-skills", "checklist", SKILLS),
        Tab("saved", "saved-learning", "bookmark", SAVED),
    )),
    "en": CourseTabs((
        Tab("course", "learn-hub", "book", _("Курс")),
        Tab("reading", "english-reading", "reading", READING),
        Tab("diagnostic", "english-diagnostic", "target", DIAGNOSTIC),
        Tab("skills", "course-skills", "checklist", SKILLS),
        Tab("saved", "saved-learning", "bookmark", SAVED),
    )),
    "es": CourseTabs(
        (
            Tab("course", "learn-hub", "book", _("Курс"), keep_level=True),
            Tab("reading", "spanish-reading-library", "reading", READING, keep_level=True, legacy_marker="reading"),
            Tab("diagnostic", "spanish-diagnostic", "target", DIAGNOSTIC, legacy_marker="diagnostic"),
            Tab("skills", "course-skills", "checklist", SKILLS),
            Tab("saved", "saved-learning", "bookmark", SAVED),
        ),
        levels=SPANISH_LEVELS, legacy_class="spanish-learn-tabs",
    ),
}


@register.inclusion_tag("partials/course_learn_tabs.html")
def course_learn_tabs(course_code, active, level=""):
    spec = COURSE_TABS.get(course_code)
    if spec is None:
        return {"tabs": ()}
    language = (get_language() or "ru").split("-", 1)[0]
    suffix = "?" + urlencode({"level": level}) if level in spec.levels else ""
    return {
        "course": course_code,
        "layout": spec.layout,
        "legacy_class": spec.legacy_class,
        "tabs": [
            {
                "key": t.key,
                "href": reverse(t.route) + (suffix if t.keep_level else ""),
                "active": t.key == active,
                "label": t.label.get(language, t.label["ru"]) if isinstance(t.label, dict) else t.label,
                "icon": t.icon,
                "legacy_marker": t.legacy_marker,
            }
            for t in spec.tabs
        ],
    }
