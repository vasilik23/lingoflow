"""Generate the static Spanish dialogue recordings with Piper and FFmpeg."""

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
    model = parser.parse_args().model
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
    with tempfile.TemporaryDirectory() as work:
        for lesson in LESSONS:
            wav = Path(work) / "dialogue.wav"
            with wave.open(str(wav), "wb") as dialogue:
                dialogue.setparams((1, 2, voice.config.sample_rate, 0, "NONE", "not compressed"))
                for i, line in enumerate(lesson.dialogue_es):
                    if i:
                        dialogue.writeframes(b"\x00\x00" * int(voice.config.sample_rate * .28))
                    for chunk in voice.synthesize(line, syn_config=SynthesisConfig(speaker_id=i, length_scale=1.04)):
                        dialogue.writeframes(chunk.audio_int16_bytes)
            paths = {}
            for speed, tempo in (("normal", "1.0"), ("slow", "0.76")):
                out = audio_dir / f"{lesson.id}-{speed}.mp3"
                subprocess.run([
                    "ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af",
                    f"atempo={tempo},alimiter=limit=0.90:level=false", "-ar", "22050",
                    "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "40k", str(out),
                ], check=True)
                paths[speed] = {
                    "file": out.name,
                    "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                }
            metadata["dialogues"][lesson.id] = {"lines": list(lesson.dialogue_es), "clips": paths}
    (audio_dir / "manifest.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
