"""Offline release safety regressions. No tests call GitHub or publish anything."""
import contextlib
import io
import json
from pathlib import Path
from subprocess import CompletedProcess, CalledProcessError
import tempfile
import unittest
from unittest.mock import patch

import check_release_ref as refs
import release_assets as assets


class AssetSafety(unittest.TestCase):
    def setUp(self):
        self.digest = "a" * 64
        self.local = {"library.dll": self.digest, "archive.zip": "b" * 64}
        self.good = {"state": "uploaded", "digest": "sha256:" + self.digest}

    def test_plan(self):
        self.assertEqual(assets.missing_assets(self.local, None), ["archive.zip", "library.dll"])
        self.assertEqual(assets.missing_assets(self.local, {"library.dll": self.good}), ["archive.zip"])
        for bad in ({**self.good, "state": "starter"}, {**self.good, "digest": None},
                    {**self.good, "digest": "sha256:" + "c" * 64}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                assets.missing_assets(self.local, {"library.dll": bad})

    def test_remote_errors_are_not_missing_releases(self):
        for detail in ("HTTP 403", "HTTP 502", "connection refused", "HTTP 404"):
            with self.subTest(detail=detail), patch("release_assets.subprocess.run",
                    return_value=CompletedProcess([], 1, "", detail)):
                if detail == "HTTP 404":
                    self.assertIsNone(assets.remote_inventory("v1.0.0"))
                else:
                    with self.assertRaises(RuntimeError):
                        assets.remote_inventory("v1.0.0")

    def test_inventory_requires_each_target_and_rejects_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def make(directory, name):
                d = root / directory
                d.mkdir(exist_ok=True)
                f = d / name
                f.touch()
                return f
            for key in assets.NATIVE:
                make("c-packages", assets.native_name(key))
            make("c-packages", "novelai_image_sdk_c-win-x64.lib")
            make("c-packages", "novelai-image-sdk-cpp-1.0.0.tar.gz")
            make("csharp-package", "NovelAiImageSdk.1.0.0.nupkg")
            make("swift", assets.SWIFT)
            for target in assets.NODE:
                make("node-" + target, f"novelai_image_ffi_napi.{target}.node")
            for platform in assets.WHEELS:
                name = f"novelai_image_sdk-1.0.0-py3-none-{platform}.whl"
                make("wheel-" + platform, name)
            self.assertEqual(len(assets.collect(root, "1.0.0")), 18)
            duplicate = make("wheel-duplicate", name)
            with self.assertRaises(ValueError):
                assets.collect(root, "1.0.0")
            duplicate.unlink()
            (root / "c-packages" / assets.native_name("mac-x64")).unlink()
            with self.assertRaises(ValueError):
                assets.collect(root, "1.0.0")

    def test_pins_are_from_immutable_consumers(self):
        native = {platform: self.digest for platform in assets.NATIVE}
        local = {assets.native_name(key): value for key, value in native.items()}
        local[assets.SWIFT] = self.digest
        with patch("release_assets.subprocess.run", return_value=CompletedProcess([], 0)), \
             patch("release_assets.checked", return_value=json.dumps(native)) as read_tag, \
             patch.object(Path, "read_text", return_value=f'checksum: "{self.digest}"'):
            assets.verify_pins(local, "1.0.0")
            self.assertIn("refs/tags/bindings/go/v1.0.0:bindings/go/checksums.json",
                          read_tag.call_args.args)
            for key in [assets.SWIFT, assets.native_name("win-x64")]:
                with self.subTest(name=key), self.assertRaises(ValueError):
                    assets.verify_pins({**local, key: "c" * 64}, "1.0.0")

    def test_no_writes_until_whole_inventory_passes(self):
        files = {name: Path(name) for name in self.local}
        bad = {"library.dll": {**self.good, "digest": "sha256:" + "c" * 64}}
        with patch("sys.argv", ["script", "publish", "1.0.0", "unused"]), \
             patch("release_assets.collect", return_value=files), \
             patch("release_assets.sha", side_effect=lambda p: self.local[p.name]), \
             patch("release_assets.verify_pins"), patch("release_assets.remote_inventory", return_value=bad), \
             patch("release_assets.subprocess.run") as write, self.assertRaises(ValueError):
            assets.main()
        write.assert_not_called()

    def test_add_only_missing_and_verify_uploaded_digest(self):
        files = {name: Path(name) for name in self.local}
        old = {"library.dll": self.good}
        new = {**old, "archive.zip": {"state": "uploaded", "digest": "sha256:" + "b" * 64}}
        with patch("sys.argv", ["script", "publish", "1.0.0", "unused"]), \
             patch("release_assets.collect", return_value=files), \
             patch("release_assets.sha", side_effect=lambda p: self.local[p.name]), \
             patch("release_assets.verify_pins"), patch("release_assets.remote_inventory", side_effect=[old, new]), \
             patch("release_assets.subprocess.run") as write, contextlib.redirect_stdout(io.StringIO()):
            assets.main()
        write.assert_called_once_with(["gh", "release", "upload", "v1.0.0", "archive.zip"], check=True)

    def test_ref_checks_source_identity_and_main_ancestry(self):
        with patch("check_release_ref.commit", side_effect=["abc", "xyz"]), \
             patch("check_release_ref.subprocess.run") as git, self.assertRaises(ValueError):
            refs.verify("1.0.0")
        git.assert_not_called()
        with patch("check_release_ref.commit", return_value="abc"), \
             patch("check_release_ref.subprocess.run", side_effect=CalledProcessError(1, [])) as git, \
             self.assertRaises(CalledProcessError):
            refs.verify("1.0.0")
        git.assert_called_once_with(["git", "merge-base", "--is-ancestor", "abc",
                                     "refs/remotes/origin/main"], check=True)


if __name__ == "__main__":
    unittest.main()
