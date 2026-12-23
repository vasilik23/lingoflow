"""English A1-B2 web course package loader."""

from functools import lru_cache
from pathlib import Path

from django.conf import settings

from polskiflow.package_courses import load_package_course

ENGLISH_COURSE_ID = "en"
_PACKAGE_PATH = Path(__file__).parent / "learning" / "course_packages" / "english-a1-b2.json"


def english_course_enabled() -> bool:
    return bool(
        getattr(settings, "STUDY_LANGUAGE_SWITCH_ENABLED", False)
        and getattr(settings, "ENGLISH_COURSE_ENABLED", True)
        and _PACKAGE_PATH.is_file()
    )


@lru_cache(maxsize=1)
def english_course():
    return load_package_course(_PACKAGE_PATH)
