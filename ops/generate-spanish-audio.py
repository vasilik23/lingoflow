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
    parser.add_argument("--missing-only", action="store_true", help="Keep existing recordings and generate only missing lessons")
    options = parser.parse_args()
    if options.phrases_only and options.missing_only:
        parser.error("--phrases-only and --missing-only cannot be combined")
    model = options.model
    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        from piper import PiperVoice, SynthesisConfig
    try:
        sys.path.insert(0, str(ROOT / "backend"))
        from polskiflow.spanish_lessons import LESSONS

        lessons_data = [(l.id, list(l.dialogue_es), l.phrase) for l in LESSONS]
    except ImportError:
        backend_python = ROOT / "backend/.venv/bin/python"
        dump = subprocess.check_output(
            [
                str(backend_python),
                "-c",
                (
                    "import json, os, sys; sys.path.insert(0, 'backend'); "
                    "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'polskiflow.settings'); "
                    "import django; django.setup(); "
                    "from polskiflow.spanish_lessons import LESSONS; "
                    "print(json.dumps([(l.id, list(l.dialogue_es), l.phrase) for l in LESSONS]))"
                ),
            ],
            cwd=str(ROOT),
            text=True,
        )
        lessons_data = json.loads(dump)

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
        "phrases": {},
    }
    manifest_path = audio_dir / "manifest.json"
    if options.phrases_only or options.missing_only:
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        if original.get("model_sha256") != metadata["model_sha256"]:
            parser.error("incremental generation requires the same source voice model")
        metadata = original
    if not options.missing_only:
        metadata["phrases"] = {}
    jobs = [
        ("phrases", lesson_id, f"{lesson_id}-phrase", (phrase,))
        for lesson_id, _, phrase in lessons_data
    ]
    if not options.phrases_only:
        jobs = [
            ("dialogues", lesson_id, lesson_id, tuple(dialogue_es))
            for lesson_id, dialogue_es, _ in lessons_data
        ] + jobs
    if options.missing_only:
        jobs = [
            job for job in jobs
            if job[1] not in metadata.get(job[0], {})
            or list(job[3]) != metadata[job[0]][job[1]].get("lines")
            or not all((audio_dir / f"{job[2]}-{speed}.mp3").exists() for speed in ("normal", "slow"))
        ]
    import shutil
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        import imageio_ffmpeg
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()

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
                    ffmpeg_bin, "-v", "error", "-y", "-i", str(wav), "-af",
                    f"atempo={tempo},alimiter=limit=0.90:level=false", "-ar", "22050",
                    "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "40k", str(out),
                ], check=True)
                paths[speed] = {
                    "file": out.name,
                    "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                }
            metadata[group][lesson_id] = {"lines": list(lines), "clips": paths}
    for group in ("dialogues", "phrases"):
        metadata[group] = {
            lesson_id: metadata[group][lesson_id]
            for lesson_id, _, _ in lessons_data
            if lesson_id in metadata[group]
        }
    manifest_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
