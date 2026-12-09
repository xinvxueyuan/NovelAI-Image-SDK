"""Validate README code against an installed wheel, entirely offline."""

import asyncio
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from novelai_image_sdk import Credentials, NovelAiClient, list_models

README = Path(__file__).resolve().parents[1] / "README.md"


class ConsumerTest(unittest.TestCase):
    def test_wheel_and_readme(self):
        self.assertTrue(list_models())
        blocks = re.findall(r"\x60\x60\x60python\n(.*?)\n\x60\x60\x60", README.read_text("utf-8"), re.S)
        self.assertEqual(len(blocks), 2)
        # Only the paid action is mocked. Exercise the real constructor,
        # records, validation, pricing, and awaiting contract from the wheel.
        self.assertTrue(asyncio.iscoroutinefunction(NovelAiClient.generate))
        image = SimpleNamespace(filename="provider-name.png", data=b"example")
        generate = AsyncMock(return_value=[image])
        old_cwd = Path.cwd()
        with TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                with patch.dict(os.environ, {"NOVELAI_TOKEN": "a" * 64}), patch.object(NovelAiClient, "generate", generate):
                    for block in blocks:
                        exec(compile(block, str(README), "exec"), {})
                    generate.assert_awaited_once()
                    self.assertEqual(Path("image-001.png").read_bytes(), b"example")
                    self.assertFalse(Path(image.filename).exists())
                    Path("image-001.png").write_bytes(b"keep")
                    with self.assertRaises(FileExistsError):
                        exec(compile(blocks[0], str(README), "exec"), {})
                    self.assertEqual(Path("image-001.png").read_bytes(), b"keep")
            finally:
                os.chdir(old_cwd)

    def test_credentials_rendering(self):
        marker = "example-secret-marker"
        for creds in (Credentials(token=marker, username=None, password=None),
                      Credentials(token=None, username=marker, password=marker)):
            for rendered in (str(creds), repr(creds)):
                self.assertNotIn(marker, rendered)


if __name__ == "__main__":
    unittest.main()
