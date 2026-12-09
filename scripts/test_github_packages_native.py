"""Offline protocol tests for the native mirror; no external CLI publishes or HTTP traffic."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

script = Path(__file__).with_name("github_packages_native.sh")
code = script.read_text(encoding="utf-8").split("<<'PY'\n", 1)[1].removesuffix("PY\n")
gh = types.ModuleType("mirror")
exec(compile(code, str(script), "exec"), gh.__dict__)
V = "0.3.3"


def seal(root):
    files = sorted(p for p in root.iterdir() if p.name != "SHA256SUMS")
    (root / "SHA256SUMS").write_text("".join(f"{gh.digest(p)}  {p.name}\n" for p in files))


def fixture(root, mode):
    files = gh.names(mode, V)
    if mode == "npm":
        for tag, fn in zip(gh.TAGS, files):
            meta = {"name": gh.SCOPE + ("-" + tag if tag else ""), "version": V}
            if not tag:
                meta["optionalDependencies"] = {f"{gh.SCOPE}-{t}": V for t in gh.TAGS if t}
            raw = json.dumps(meta).encode()
            with tarfile.open(root / fn, "w:gz") as tar:
                member = tarfile.TarInfo("package/package.json")
                member.size = len(raw)
                tar.addfile(member, BytesIO(raw))
    elif mode == "maven":
        with ZipFile(root / files[0], "w") as jar:
            jar.writestr("io/github/xinvxueyuan/novelai/image/sdk/NativeLoader.class", b"fixture")
        (root / files[1]).write_text(f"<project><groupId>{gh.GAV[0]}</groupId>"
                                     f"<artifactId>{gh.GAV[1]}</artifactId><version>{V}</version></project>")
    else:
        with ZipFile(root / files[0], "w") as nuget:
            nuget.writestr("NovelAiImageSdk.nuspec",
                           f"<package><metadata><id>{gh.NUGET}</id><version>{V}</version></metadata></package>")
    seal(root)
    return gh.validate_inventory(mode, root, V)


class NativeMirror(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "data"
        self.root.mkdir()
        self.tmp = self.root.parent / "cli"
        self.tmp.mkdir()

    def test_every_local_mode_without_credentials(self):
        for mode in ("npm", "maven", "nuget"):
            path = self.root / mode
            path.mkdir()
            expected = fixture(path, mode)
            with patch.dict(gh.os.environ, {}, clear=True), patch.object(gh, "Registry", side_effect=AssertionError):
                with patch.object(sys, "argv", ["mirror", mode, str(path), V, "--check"]):
                    gh.main()
            file = path / next(iter(expected))
            file.write_bytes(b"not the sealed file")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                gh.validate_inventory(mode, path, V)

    def test_manifest_inventory_and_coordinates(self):
        sealed = fixture(self.root, "nuget")
        with ZipFile(self.root / next(iter(sealed)), "w") as z:
            z.writestr("x.nuspec", "<package><metadata><id>Other</id></metadata></package>")
        seal(self.root)
        with self.assertRaisesRegex(ValueError, "incorrect id"):
            gh.validate_inventory("nuget", self.root, V)
        (self.root / "unexpected").touch()
        with self.assertRaisesRegex(ValueError, "inventory"):
            gh.validate_inventory("nuget", self.root, V)

    def test_npm_root_preflight_prevents_partial_publish(self):
        hashes = fixture(self.root, "npm")
        def existing(reg, name, version):
            return "different" if name == gh.SCOPE else None
        with patch.object(gh, "npm_remote", existing), patch.object(gh.subprocess, "run") as call:
            with self.assertRaisesRegex(ValueError, "DIFFERENT"):
                gh.npm_publish(self.root, V, hashes, None, self.tmp)
            call.assert_not_called()

    def test_npm_writes_sealed_tar_order_once(self):
        hashes = fixture(self.root, "npm")
        existing, seen = {}, []
        def command(args, **kw):
            file = Path(args[2])
            self.assertTrue(file.is_file())
            self.assertIn("--ignore-scripts", args)
            self.assertIn("--registry=https://npm.pkg.github.com", args)
            tag = gh.TAGS[gh.names("npm", V).index(file.name)]
            name = gh.SCOPE + ("-" + tag if tag else "")
            seen.append(name)
            existing[name] = gh.digest(file)
        with patch.object(gh, "npm_remote", side_effect=lambda _, name, v: existing.get(name)):
            with patch.object(gh.subprocess, "run", side_effect=command):
                for _ in range(2):
                    gh.npm_publish(self.root, V, hashes, None, self.tmp)
        self.assertEqual(seen, [gh.SCOPE + ("-" + tag if tag else "") for tag in gh.TAGS])

    def test_maven_exact_partial_and_difference(self):
        hashes = fixture(self.root, "maven")
        jar, pom = gh.names("maven", V)
        state = {jar: hashes[jar]}
        reg = types.SimpleNamespace(fetch=lambda url, **kw: state.get(url.rsplit("/", 1)[-1]))
        with patch.object(gh.subprocess, "run") as cli:
            with self.assertRaisesRegex(ValueError, "partial"):
                gh.maven_publish(self.root, V, hashes, reg, self.tmp)
            state[pom] = "DIFFERENT"
            with self.assertRaisesRegex(ValueError, "DIFFERENT"):
                gh.maven_publish(self.root, V, hashes, reg, self.tmp)
            state[pom] = hashes[pom]
            gh.maven_publish(self.root, V, hashes, reg, self.tmp)
            cli.assert_not_called()
            state.clear()
            def deploy(args, **kw):
                self.assertIn(f"-Dfile={self.root / jar}", args)
                self.assertIn(f"-DpomFile={self.root / pom}", args)
                self.assertIn("-Durl=https://maven.pkg.github.com/xinvxueyuan/NovelAI-Image-SDK", args)
                self.assertNotIn("publish", args)
                state.update(hashes)
            cli.side_effect = deploy
            gh.maven_publish(self.root, V, hashes, reg, self.tmp)
            cli.assert_called_once()

    def test_nuget_discovers_v3_put_raw_package_and_rereads(self):
        hashes = fixture(self.root, "nuget")
        file = self.root / next(iter(hashes))
        base = "https://nuget.pkg.github.com/xinvxueyuan"
        refs = {"resources": [{"@type": "PackageBaseAddress/3.0.0", "@id": base + "/download"},
                              {"@type": "PackagePublish/2.0.0", "@id": base}]}
        writes = []
        def fetch(url, **kw):
            if url == base + "/index.json":
                return refs
            if kw.get("put"):
                self.assertEqual(url, base)
                body, mime = kw["put"]
                boundary = mime.split("boundary=")[1].encode()
                self.assertTrue(body.startswith(b"--" + boundary))
                payload = body.split(b"\r\n\r\n", 1)[1].removesuffix(b"\r\n--" + boundary + b"--\r\n")
                self.assertEqual(payload, file.read_bytes())
                writes.append(hashlib.sha256(payload).hexdigest())
                return True
            self.assertEqual(url, f"{base}/download/novelaiimagesdk/{V}/novelaiimagesdk.{V}.nupkg")
            return writes[-1] if writes else None
        reg = types.SimpleNamespace(fetch=fetch)
        for _ in range(2):
            gh.nuget_publish(self.root, V, hashes, reg)
        self.assertEqual(len(writes), 1)
        refs["resources"][1]["@id"] = "https://evil.invalid/upload"
        with self.assertRaisesRegex(ValueError, "unexpected NuGet service"):
            gh.nuget_publish(self.root, V, hashes, reg)

    def test_redirect_never_forwards_token_to_blob(self):
        reg = gh.Registry(gh.NUGET_HOST, "example", "synthetic-token")
        calls = []
        def open_req(req, timeout):
            calls.append(req)
            if len(calls) == 1:
                raise HTTPError(req.full_url, 302, "", {"Location": "https://pkg-containers.githubusercontent.com/blob"},
                                BytesIO(b""))
            return BytesIO(b"original")
        reg.http = types.SimpleNamespace(open=open_req)
        self.assertEqual(reg.fetch("https://nuget.pkg.github.com/owner/download", content=True),
                         hashlib.sha256(b"original").hexdigest())
        self.assertTrue(calls[0].get_header("Authorization").startswith("Basic "))
        self.assertIsNone(calls[1].get_header("Authorization"))

    def test_nuget_authentication_and_no_mutating_redirect(self):
        reg = gh.Registry(gh.NUGET_HOST, "example", "synthetic-token")
        hits = []
        def reject(req, timeout):
            hits.append(req)
            self.assertEqual(req.get_method(), "PUT")
            self.assertEqual(req.get_header("X-nuget-apikey"), "synthetic-token")
            self.assertTrue(req.get_header("Authorization").startswith("Basic "))
            raise HTTPError(req.full_url, 307, "", {"Location": "https://untrusted.invalid"}, BytesIO(b""))
        reg.http = types.SimpleNamespace(open=reject)
        with self.assertRaisesRegex(RuntimeError, "HTTP 307"):
            reg.fetch("https://nuget.pkg.github.com/owner", put=(b"data", "multipart/form-data; boundary=x"))
        self.assertEqual(len(hits), 1)


if __name__ == "__main__":
    unittest.main()
