"""Generate Piper Spanish reading recordings (normal + slow MP3) and manifest."""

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
    parser.add_argument(
        "--missing-only",
        action="store_true",
        help="Keep existing recordings and generate only missing or changed readings",
    )
    options = parser.parse_args()
    model = options.model

    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        from piper import PiperVoice, SynthesisConfig

    try:
        sys.path.insert(0, str(ROOT / "backend"))
        from polskiflow.spanish_reading import READINGS

        readings_data = [(r.id, [r.title_es, *r.paragraphs]) for r in READINGS]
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
                    "from polskiflow.spanish_reading import READINGS; "
                    "print(json.dumps([(r.id, [r.title_es, *r.paragraphs]) for r in READINGS]))"
                ),
            ],
            cwd=str(ROOT),
            text=True,
        )
        readings_data = json.loads(dump)

    voice = PiperVoice.load(str(model))
    audio_dir = ROOT / "backend/polskiflow/learning/static/polskiflow/audio/spanish/reading"
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = audio_dir / "manifest.json"
    model_sha = hashlib.sha256(model.read_bytes()).hexdigest()

    metadata = {
        "voice": VOICE,
        "model_card": CARD,
        "model_sha256": model_sha,
        "dataset": "Spanish Harvard (Sharvard) Corpus",
        "dataset_source": "https://datashare.ed.ac.uk/handle/10283/574",
        "dataset_license": "CC BY 3.0",
        "readings": {},
    }
    if options.missing_only and manifest_path.exists():
        original = json.loads(manifest_path.read_text(encoding="utf-8"))
        if original.get("model_sha256") != model_sha:
            parser.error("incremental generation requires the same source voice model")
        metadata = original

    jobs = []
    for reading_id, lines in readings_data:
        existing = metadata.get("readings", {}).get(reading_id)
        if (
            options.missing_only
            and existing
            and existing.get("lines") == lines
            and all((audio_dir / f"{reading_id}-{speed}.mp3").exists() for speed in ("normal", "slow"))
        ):
            continue
        jobs.append((reading_id, lines))

    import shutil
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        import imageio_ffmpeg
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()

    print(f"Synthesizing {len(jobs)}/{len(readings_data)} Spanish reading texts with {VOICE}...")
    with tempfile.TemporaryDirectory() as work:
        for idx, (reading_id, lines) in enumerate(jobs, start=1):
            wav = Path(work) / f"{reading_id}.wav"
            with wave.open(str(wav), "wb") as out_wav:
                out_wav.setparams((1, 2, voice.config.sample_rate, 0, "NONE", "not compressed"))
                for i, line in enumerate(lines):
                    if i:
                        pause = 0.45 if i == 1 else 0.35
                        out_wav.writeframes(b"\x00\x00" * int(voice.config.sample_rate * pause))
                    for chunk in voice.synthesize(
                        line,
                        syn_config=SynthesisConfig(speaker_id=0, length_scale=1.04),
                    ):
                        out_wav.writeframes(chunk.audio_int16_bytes)
            clips = {}
            for speed, tempo in (("normal", "1.0"), ("slow", "0.78")):
                out_mp3 = audio_dir / f"{reading_id}-{speed}.mp3"
                subprocess.run(
                    [
                        ffmpeg_bin, "-v", "error", "-y", "-i", str(wav), "-af",
                        f"atempo={tempo},alimiter=limit=0.90:level=false",
                        "-ar", "22050", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "40k",
                        str(out_mp3),
                    ],
                    check=True,
                )
                clips[speed] = {
                    "file": out_mp3.name,
                    "sha256": hashlib.sha256(out_mp3.read_bytes()).hexdigest(),
                }
            metadata["readings"][reading_id] = {"lines": lines, "clips": clips}
            print(f"  [{idx}/{len(jobs)}] {reading_id} done")

    metadata["readings"] = {
        reading_id: metadata["readings"][reading_id]
        for reading_id, _ in readings_data
        if reading_id in metadata["readings"]
    }
    manifest_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path} ({len(metadata['readings'])} readings)")


if __name__ == "__main__":
    main()
