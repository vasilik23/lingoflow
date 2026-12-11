"""Generate offline eSpeak NG + FFmpeg audio for the web word trainer."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from polskiflow.word_deck_data import COURSE_COLUMNS, COURSE_LOCALES, DECKS


def main():
    out = ROOT / "backend/polskiflow/word_audio"
    out.mkdir(exist_ok=True)
    metadata = {
        "synthesizer": "eSpeak NG", "source": "https://github.com/espeak-ng/espeak-ng",
        "clips": {},
    }
    for course, voice in COURSE_LOCALES.items():
        metadata["clips"][course] = {}
        with ZipFile(out / f"{course}.zip", "w", compression=ZIP_STORED) as bank:
            for level, topics in DECKS.items():
                for topic, (_, words) in topics.items():
                    for pos, word in enumerate(words, 1):
                        path = f"{level}/{topic}/{pos}.mp3"
                        text = word[COURSE_COLUMNS[course]]
                        wave = subprocess.run(
                            ["espeak-ng", "--stdout", "--stdin", "-v", voice, "-s", "135"],
                            input=(text.replace("’", "'") + "\n").encode(),
                            check=True, stdout=subprocess.PIPE,
                        ).stdout
                        audio = subprocess.run(
                            ["ffmpeg", "-v", "error", "-f", "wav", "-i", "pipe:0",
                             "-af", "apad=pad_dur=0.1", "-ar", "22050", "-ac", "1",
                             "-codec:a", "libmp3lame", "-b:a", "24k", "-f", "mp3", "pipe:1"],
                            input=wave, check=True, stdout=subprocess.PIPE,
                        ).stdout
                        if len(audio) < 1200:
                            raise ValueError(f"Voice clip too short: {course} {path}")
                        bank.writestr(ZipInfo(path), audio)
                        metadata["clips"][course][path] = text
        print(f"{course}: {len(metadata['clips'][course])} clips", flush=True)
    (out / "manifest.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
