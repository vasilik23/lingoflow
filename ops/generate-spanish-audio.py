"""Generate the static Spanish dialogue and recall recordings with Piper and FFmpeg."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
VOICE = "es_ES-sharvard-medium"
REVISION = "9642c3d66c983be64ac78d7c95eaa30aee17f638"
CARD = f"https://huggingface.co/rhasspy/piper-voices/raw/{REVISION}/es/es_ES/sharvard/medium/MODEL_CARD"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--phrases-only", action="store_true", help="Keep existing dialogue files and manifest entries")
    options = parser.parse_args()
    model = options.model
    from piper_tts import PiperVoice, SynthesisConfig
    sys.path.insert(0, str(ROOT / "backend"))
    from polskiflow.spanish_lessons import LESSONS

    voice = PiperVoice.load(str(model))
    audio_dir = ROOT / "backend/polskiflow/learning/static/polskiflow/audio/spanish"
    audio_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "voice": VOICE,
        "model_card": CARD,
        "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "dataset": "Spanish Harvard (Sharvard) Corpus",
        "dataset_source": "https://datashare.ed.ac.uk/handle/10283/574",
        "dataset_license": "CC BY 3.0",
        "dialogues": {},
    }
    manifest_path = audio_dir / "manifest.json"
    if options.phrases_only:
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        if original.get("model_sha256") != metadata["model_sha256"]:
            parser.error("--phrases-only requires the same source voice model")
        metadata = original
    metadata["phrases"] = {}
    jobs = [
        ("phrases", lesson.id, f"{lesson.id}-phrase", (lesson.phrase,))
        for lesson in LESSONS
    ]
    if not options.phrases_only:
        jobs = [
            ("dialogues", lesson.id, lesson.id, lesson.dialogue_es)
            for lesson in LESSONS
        ] + jobs
    with tempfile.TemporaryDirectory() as work:
        for group, lesson_id, stem, lines in jobs:
            wav = Path(work) / "clip.wav"
            with wave.open(str(wav), "wb") as dialogue:
                dialogue.setparams((1, 2, voice.config.sample_rate, 0, "NONE", "not compressed"))
                for i, line in enumerate(lines):
                    if i:
                        dialogue.writeframes(b"\x00\x00" * int(voice.config.sample_rate * .28))
                    for chunk in voice.synthesize(line, syn_config=SynthesisConfig(speaker_id=i, length_scale=1.04)):
                        dialogue.writeframes(chunk.audio_int16_bytes)
            paths = {}
            for speed, tempo in (("normal", "1.0"), ("slow", "0.76")):
                out = audio_dir / f"{stem}-{speed}.mp3"
                subprocess.run([
                    "ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af",
                    f"atempo={tempo},alimiter=limit=0.90:level=false", "-ar", "22050",
                    "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "40k", str(out),
                ], check=True)
                paths[speed] = {
                    "file": out.name,
                    "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                }
            metadata[group][lesson_id] = {"lines": list(lines), "clips": paths}
    manifest_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
