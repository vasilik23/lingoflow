import json
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class PackageAudioIntegrityTests(SimpleTestCase):
    def test_all_english_and_italian_package_audio_files_exist(self):
        static_root = Path(settings.BASE_DIR) / "polskiflow/learning/static/polskiflow"
        pkg_root = Path(settings.BASE_DIR) / "polskiflow/learning/course_packages"
        missing = []
        checked = 0

        def walk_audio(node, prefix):
            nonlocal checked
            if isinstance(node, dict):
                for key, val in node.items():
                    if isinstance(val, str) and val.endswith(".mp3"):
                        checked += 1
                        rel = val.lstrip("/")
                        if rel.startswith("static/polskiflow/"):
                            rel = rel.removeprefix("static/polskiflow/")
                        elif rel.startswith("polskiflow/"):
                            rel = rel.removeprefix("polskiflow/")
                        target = static_root / rel
                        if not target.is_file() or target.stat().st_size == 0:
                            missing.append(f"{prefix}: {val}")
                    else:
                        walk_audio(val, prefix)
            elif isinstance(node, list):
                for item in node:
                    walk_audio(item, prefix)

        for filename in ("english-a1-b2.json", "italian-pilot-a1.json"):
            data = json.loads((pkg_root / filename).read_text(encoding="utf-8"))
            walk_audio(data, filename)

        self.assertGreater(checked, 0, "Expected audio references in EN/IT course packages")
        self.assertEqual(missing, [], f"Missing or empty audio assets: {missing[:10]}")
