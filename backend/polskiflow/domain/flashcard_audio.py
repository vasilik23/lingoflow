"""Generated Piper A1-A2 flashcard audio clips matched by exact Polish text hash."""
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from polskiflow.audio_cdn import audio_static_url

MANIFEST = Path(__file__).with_suffix(".json")


@lru_cache(maxsize=1)
def manifest() -> dict:
    if not MANIFEST.is_file():
        return {}
    return json.loads(MANIFEST.read_text(encoding="utf-8")).get("clips", {})


def flashcard_audio_url(polish_text: str | None) -> str | None:
    if not isinstance(polish_text, str) or not polish_text.strip():
        return None
    digest = sha256(polish_text.encode("utf-8")).hexdigest()
    clip = manifest().get(digest)
    if not clip or clip.get("transcript_sha256") != digest:
        return None
    return audio_static_url(clip["path"], version=clip["sha256"][:12])
