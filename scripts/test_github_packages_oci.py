"""No credentials, remote writes, or Git source from outside the test fixture."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import github_packages_oci as o


class StageTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.art = self.root / "artifacts"
        self.ver = "0.3.3"
        self.rev = "c" * 40
        self.checkout = self.root / "src"
        self.layout = self.root / "oci"

        def asset(group, name, data):
            p = self.art / group / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            return p

        for platform in o.WHEELS:
            asset(f"wheel-{platform}", f"novelai_image_sdk-{self.ver}-py3-none-{platform}.whl", platform.encode())
        asset("swift", o.SWIFT, b"swift")
        crate = asset("rust-crate", f"novelai-image-sdk-{self.ver}.crate", b"the exact crate")
        self.crate_checksum = o.file_hash(crate)
        self.archive = self.art / "c-packages" / f"novelai-image-sdk-cpp-{self.ver}.tar.gz"
        members = {}
        self.pins = {}
        for platform, ext in o.NATIVE.items():
            data = platform.encode()
            f = asset("c-packages", o.native_name(platform), data)
            self.pins[platform] = o.file_hash(f)
            prefix = "" if platform == "win-x64" else "lib"
            members[f"./lib/{platform}/{prefix}novelai_image_sdk_c.{ext}"] = data
        asset("c-packages", "novelai_image_sdk_c-win-x64.lib", b"import")
        members["./lib/win-x64/novelai_image_sdk_c.dll.lib"] = b"import"
        with tarfile.open(self.archive, "w:gz") as tar:
            for name, data in members.items():
                member = tarfile.TarInfo(name)
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))

        source = {"go.mod": f"module {o.GO_PATH}\n".encode(), "go.sum": b"sums",
                  "native.go": b"package novelai", "checksums.json": b"previous release"}
        blobs = {hashlib.sha1(data).hexdigest(): data for data in source.values()}
        entries = b"".join(b"100644 blob " + hashlib.sha1(data).hexdigest().encode() + b"\t" + key.encode() + b"\0"
                           for key, data in source.items())

        def git(_src, *args):
            if args[0] == "rev-parse":
                return self.rev.encode()
            if args[0] == "cat-file":
                return blobs[args[-1]]
            if args[0] == "ls-tree":
                return entries
            self.assertEqual(args[0], "show")
            name = args[1].split(":", 1)[1]
            return {"LICENSE": b"MIT license", "Cargo.toml": f'[workspace.package]\nversion="{self.ver}"'.encode(),
                    "bindings/go/checksums.json": json.dumps(self.pins).encode(),
                    "bindings/swift/Package.swift": ('    checksum: "' + o.digest(b"swift") + '"').encode()}[name]

        self.addCleanup(patch.stopall)
        patch.object(o, "git", side_effect=git).start()
        patch.object(o.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)).start()

    def stage(self, path=None):
        return o.stage(self.ver, self.art, self.checkout, "example/NovelAI", path or self.layout, self.crate_checksum)

    def test_reproducible_layout_go_checksums_and_every_opaque_release_byte(self):
        expected = self.stage()
        self.assertEqual(self.stage(self.root / "again"), expected)
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.stage()
        blobs = self.layout / "blobs/sha256"
        index = json.loads((self.layout / "index.json").read_bytes())
        entry, = index["manifests"]
        self.assertEqual(entry["digest"], expected)
        self.assertEqual(entry["annotations"][o.ANNOTATION + "ref.name"], self.ver)
        raw_manifest = (blobs / expected[7:]).read_bytes()
        self.assertEqual(o.digest(raw_manifest), expected[7:])
        manifest = json.loads(raw_manifest)
        self.assertEqual(manifest["annotations"][o.ANNOTATION + "revision"], self.rev)
        self.assertEqual(manifest["annotations"][o.ANNOTATION + "source"], "https://github.com/example/novelai")
        layers = {s["annotations"][o.ANNOTATION + "title"]: s for s in manifest["layers"]}
        sums = (blobs / layers["SHA256SUMS"]["digest"][7:]).read_text("ascii").splitlines()
        self.assertEqual(sums, [f"{s['digest'][7:]}  {n}" for n, s in sorted(layers.items()) if n != "SHA256SUMS"])
        for name, path in o.inventory(self.art, self.ver).items():
            self.assertEqual((blobs / layers[name]["digest"][7:]).read_bytes(), path.read_bytes())
        go = blobs / layers[f"novelai-image-sdk-go-{self.ver}.tar.gz"]["digest"][7:]
        with tarfile.open(go) as tar:
            self.assertEqual(json.load(tar.extractfile("go/checksums.json")), self.pins)
            self.assertEqual(tar.extractfile("go/LICENSE").read(), b"MIT license")
            self.assertEqual(tar.extractfile("go/go.mod").read().decode().strip(), "module " + o.GO_PATH)

    def test_reject_missing_wheel_extra_duplicate_or_misfiled_payload(self):
        wheel = next(self.art.glob("wheel-*/*.whl"))
        duplicate = self.art / "wheel-extra"
        duplicate.mkdir()
        shutil.copyfile(wheel, duplicate / wheel.name)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.stage()
        (duplicate / wheel.name).unlink()
        duplicate.rmdir()
        misplaced = self.art / "c-packages" / wheel.name
        wheel.rename(misplaced)
        with self.assertRaises(ValueError):
            self.stage()
        misplaced.unlink()
        wheel.parent.rmdir()
        with self.assertRaisesRegex(ValueError, "wheel"):
            self.stage()

    def test_fail_closed_for_changed_official_files_and_tag_pins(self):
        self.crate_checksum = "0" * 64
        with self.assertRaisesRegex(ValueError, "crates.io"):
            self.stage()
        self.crate_checksum = o.digest(b"the exact crate")
        swift = self.art / "swift" / o.SWIFT
        swift.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "Package.swift"):
            self.stage()
        swift.write_bytes(b"swift")
        (self.art / "c-packages" / o.native_name("linux-x64")).write_bytes(b"rebuilt")
        with self.assertRaisesRegex(ValueError, "different lib/linux-x64"):
            self.stage()
        with patch.object(o.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(ValueError, "immutable Go module tag"):
                self.stage()
        self.assertFalse(self.layout.exists())

    def test_fail_closed_if_git_tag_unreadable(self):
        with patch.object(o.subprocess, "run", return_value=subprocess.CompletedProcess([], 128)):
            with self.assertRaisesRegex(RuntimeError, "unable to inspect"):
                self.stage()


class PublishTests(unittest.TestCase):
    def test_source_must_be_the_exact_release_and_workspace_version(self):
        with patch.object(o, "git", side_effect=[b"a" * 40, b"b" * 40]):
            with self.assertRaisesRegex(ValueError, "exact release tag"):
                o.source_revision(Path("."), "0.3.3")
        wrong = b'[workspace.package]\nversion="0.3.2"'
        with patch.object(o, "git", side_effect=[b"a" * 40, b"a" * 40, wrong]):
            with self.assertRaisesRegex(ValueError, "Cargo.toml"):
                o.source_revision(Path("."), "0.3.3")

    def test_bad_version_repo_or_checksum_rejected(self):
        for v, r, s in [("latest", "org/sdk", "0"*64), ("1.2.3+ci", "org/sdk", "0"*64),
                        ("0.3.3", "other.io/org/sdk", "0"*64), ("0.3.3", "org/sdk", "")]:
            with self.assertRaises(ValueError):
                o.validate(v, r, s)

    def test_never_replace_existing_tag_and_verify_after_copy(self):
        target = Path("/stage/layout")
        digest = "sha256:" + "a"*64
        def attempt(reply):
            with patch.object(o, "remote_digest", side_effect=reply), patch.object(o.subprocess, "run") as run:
                o.publish(target, "0.3.3", "Owner/Repo", digest)
                return run
        attempt([digest]).assert_not_called()
        attempt([None, digest]).assert_called_once_with(
            ["oras", "cp", "--from-oci-layout", f"./layout@{digest}", "ghcr.io/owner/repo-dist:0.3.3"],
            cwd=target.parent, check=True)
        with patch.object(o, "remote_digest", return_value="sha256:" + "b"*64), patch.object(o.subprocess, "run") as run:
            with self.assertRaisesRegex(ValueError, "refusing"):
                o.publish(target, "0.3.3", "Owner/Repo", digest)
            run.assert_not_called()
        with self.assertRaisesRegex(ValueError, "post-publish"):
            attempt([None, None])

    def test_only_explicit_not_found_is_absence(self):
        ref = "ghcr.io/owner/repo-dist:0.3.3"
        for error in ("403 Forbidden", "unauthorized", "403 failed to fetch token: MANIFEST_UNKNOWN", "TLS timeout", "config file not found"):
            with patch.object(o.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", error)):
                with self.assertRaises(RuntimeError):
                    o.remote_digest(ref)
        msg = f"Error response from registry: failed to resolve digest: {ref}: not found"
        with patch.object(o.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", msg)):
            self.assertIsNone(o.remote_digest(ref))


if __name__ == "__main__":
    unittest.main()
