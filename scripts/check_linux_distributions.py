"""Require downstream Linux packages to contain the exact producer-verified ELF bytes."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile


def tar_entry(archive, name):
    with tarfile.open(archive, "r:gz") as tar:
        members = [m for m in tar if m.name.removeprefix("./") == name]
        if len(members) != 1 or not members[0].isfile():
            raise ValueError(f"missing/ambiguous regular file {archive}!{name}")
        return tar.extractfile(members[0]).read()


def expect(value, reference, label):
    if value != reference:
        raise ValueError(f"{label} differs from its verified input")


def native_packages(root, version):
    libs = root / "c-packages"
    with ZipFile(root / "csharp-package" / f"NovelAiImageSdk.{version}.nupkg") as dotnet:
        for tag in ("linux-x64", "linux-arm64"):
            filename = "libnovelai_image_sdk_c.so"
            vetted = (root / f"c-native-{tag}" / filename).read_bytes()
            expect((libs / f"novelai_image_sdk_c-{tag}.so").read_bytes(), vetted, f"Go/direct {tag}")
            cpp = tar_entry(libs / f"novelai-image-sdk-cpp-{version}.tar.gz", f"lib/{tag}/{filename}")
            expect(cpp, vetted, f"C++ {tag}")
            entry = f"runtimes/{tag}/native/{filename}"
            if dotnet.namelist().count(entry) != 1:
                raise ValueError(f"missing/ambiguous NuGet entry: {entry}")
            expect(dotnet.read(entry), vetted, f".NET {tag}")


def node_packages(root, version):
    tags = ("win32-x64-msvc", "linux-x64-gnu", "linux-arm64-gnu", "darwin-arm64", "darwin-x64")
    base = "@xinvxueyuan/novelai-image-sdk"
    expected = set()
    for tag in (*tags, ""):
        pkg = f"{base}-{tag}" if tag else base
        arc = root / f"{pkg[1:].replace('/', '-')}-{version}.tgz"
        expected.add(arc)
        manifest = json.loads(tar_entry(arc, "package/package.json"))
        if manifest["name"] != pkg or manifest["version"] != version:
            raise ValueError(f"incorrect sealed npm identity: {arc}")
        if tag:
            name = f"novelai_image_ffi_napi.{tag}.node"
            packed = tar_entry(arc, f"package/{name}")
            expect(packed, (Path("npm") / tag / name).read_bytes(), f"npm {tag}")
        else:
            if manifest["optionalDependencies"] != {f"{base}-{t}": version for t in tags}:
                raise ValueError("wrong npm native dependency pins")
            for name in ("index.js", "index.d.ts"):
                expect(tar_entry(arc, f"package/{name}"), Path(name).read_bytes(), f"root npm {name}")
    if set(root.glob("*.tgz")) != expected:
        raise ValueError("expected exactly six sealed npm tarballs")


if __name__ == "__main__":
    {"native": native_packages, "node": node_packages}[sys.argv[1]](Path(sys.argv[2]), sys.argv[3])
