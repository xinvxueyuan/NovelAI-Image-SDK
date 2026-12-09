"""Stage the five native producer files or compare their bytes to the runtime JAR."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import argparse
from pathlib import Path
import shutil
from zipfile import ZipFile

PLATFORMS = {"linux-x64": "libnovelai_image_sdk_ffi.so", "linux-arm64": "libnovelai_image_sdk_ffi.so",
             "mac-x64": "libnovelai_image_sdk_ffi.dylib", "mac-arm64": "libnovelai_image_sdk_ffi.dylib",
             "win-x64": "novelai_image_sdk_ffi.dll"}
RESOURCES = Path("bindings/kotlin/src/main/resources")


def inputs(folder):
    files = {}
    for tag, library in PLATFORMS.items():
        directory = folder / f"kotlin-native-{tag}"
        path = directory / library
        if set(directory.iterdir()) != {path} or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or ambiguous native artifact: {directory}")
        files[f"{tag}/{library}"] = path
    return files


def check(files, archive):
    with ZipFile(archive) as jar:
        libs = [i for i in jar.namelist() if i.endswith((".so", ".dylib", ".dll"))]
        if sorted(libs) != sorted(files):
            raise ValueError(f"Incorrect native entries in {archive}: {libs}")
        for entry, path in files.items():
            if jar.read(entry) != path.read_bytes():
                raise ValueError(f"{archive}!{entry} differs from {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("stage", "check"))
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("jar", nargs="?", type=Path)
    args = parser.parse_args()
    files = inputs(args.artifacts)
    if args.mode == "stage" and not args.jar:
        for name, path in files.items():
            dest = RESOURCES / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    elif args.mode == "check" and args.jar:
        check(files, args.jar)
    else:
        parser.error("stage takes an artifact directory; check also requires the runtime JAR")


if __name__ == "__main__":
    main()
