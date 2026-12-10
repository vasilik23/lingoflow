"""Shared reading entry/return contract. Courses validate their own content links."""

import re
from dataclasses import dataclass
from urllib.parse import urlencode

from django.utils.translation import get_language

_CODE = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
LABELS = {
    "ru": {"topic": "К теме", "lesson": "К итогам урока", "drill": "К упражнению"},
    "pl": {"topic": "Wróć do tematu", "lesson": "Wróć do podsumowania lekcji", "drill": "Wróć do ćwiczenia"},
    "en": {"topic": "Back to topic", "lesson": "Back to lesson summary", "drill": "Back to exercise"},
}


@dataclass(frozen=True)
class ReadingOrigin:
    kind: str
    item_id: str
    variant: str = ""

    def params(self):
        return {
            "origin": self.kind, "origin_id": self.item_id,
            **({"origin_variant": self.variant} if self.variant else {}),
        }

    @classmethod
    def from_query(cls, query):
        kind = query.get("origin", "")
        item_id = query.get("origin_id", "")
        variant = query.get("origin_variant", "")
        if not (_CODE.fullmatch(kind) and _CODE.fullmatch(item_id)) or (variant and not _CODE.fullmatch(variant)):
            return None
        return cls(kind, item_id, variant)


def reading_query(*, origin=None, **context):
    params = {key: value for key, value in context.items() if value}
    if origin:
        params.update(origin.params())
    return "?" + urlencode(params) if params else ""


def reading_origin(params, resolve):
    """Use only routes supplied by a course resolver, never a URL from a query."""
    origin = ReadingOrigin.from_query(params)
    return (origin, target) if origin and (target := resolve(origin)) else (None, None)


def origin_label(kind):
    locale = (get_language() or "ru").split("-", 1)[0]
    return LABELS.get(locale, LABELS["ru"])[kind]
