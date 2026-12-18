"""Language rules for browser activities, independent of the interface locale."""

import re
import unicodedata
from dataclasses import dataclass

_LOCALE = re.compile(r"[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*")
_MARKS = {
    "acute": "\u0301",
    "grave": "\u0300",
    "circumflex": "\u0302",
    "diaeresis": "\u0308",
}


@dataclass(frozen=True)
class CourseRules:
    voice_locale: str
    tokenization: str = "whitespace"
    ignore_marks: tuple[str, ...] = ()

    @classmethod
    def from_catalog(cls, language, value):
        if not isinstance(value, dict) or set(value) - {"voice_locale", "tokenization", "ignore_marks"}:
            raise ValueError("invalid course rules fields")
        voice = value.get("voice_locale", language)
        if (not isinstance(voice, str) or not _LOCALE.fullmatch(voice)
                or voice.split("-")[0] != language.split("-")[0]):
            raise ValueError("voice locale must match the learning language")
        tokenization = value.get("tokenization", "whitespace")
        if tokenization not in ("whitespace", "literal"):
            raise ValueError("invalid tokenization")
        marks = value.get("ignore_marks", [])
        if (not isinstance(marks, list)
                or any(not isinstance(mark, str) or mark not in _MARKS for mark in marks)
                or len(marks) != len(set(marks))):
            raise ValueError("ignore_marks must list supported marks without duplicates")
        return cls(voice, tokenization, tuple(marks))

    def normalize_text(self, text: str) -> str:
        value = unicodedata.normalize("NFC", text).strip().casefold()
        if self.ignore_marks:
            ignored = {_MARKS[mark] for mark in self.ignore_marks}
            value = "".join(char for char in unicodedata.normalize("NFD", value) if char not in ignored)
            value = unicodedata.normalize("NFC", value)
        return " ".join(value.split()) if self.tokenization == "whitespace" else value

    def accepts_text(self, submitted: str, *accepted_answers: str) -> bool:
        normalized = self.normalize_text(submitted)
        if not normalized:
            return False
        if any(normalized == self.normalize_text(answer) for answer in accepted_answers):
            return True
        if self.tokenization != "whitespace":
            return False
        stripped = _strip_punctuation(normalized)
        return bool(stripped) and any(
            stripped == _strip_punctuation(self.normalize_text(answer))
            for answer in accepted_answers
        )


def _strip_punctuation(value: str) -> str:
    return " ".join(re.sub(r"[.,!;:\"„”]+", " ", value).split())


POLISH_WEB_RULES = CourseRules("pl-PL")
SPANISH_WEB_RULES = CourseRules("es-ES")
