import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wheel_native import STEM, place_library


class WheelLayoutTest(unittest.TestCase):
    def test_platform_names_match_the_generated_loader(self):
        for platform, ext, filename in [
            ("win32", ".pyd", f"{STEM}.dll"),
            ("darwin", ".so", f"lib{STEM}.dylib"),
            ("linux", ".so", f"lib{STEM}.so"),
        ]:
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / f"{STEM}.test-abi{ext}"
                source.write_bytes(b"fixture")
                target = root / "novelai_image_sdk" / filename
                place_library(root, platform=platform)
                self.assertFalse(source.exists())
                self.assertEqual(target.read_bytes(), b"fixture")
                place_library(root, platform=platform)  # repeated build pass


if __name__ == "__main__":
    unittest.main()
