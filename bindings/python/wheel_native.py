"""Place setuptools-rust's top-level extension at the exact path UniFFI loads."""

import shutil
import sys
from pathlib import Path

STEM = "novelai_image_sdk_ffi"


def native_name(platform: str) -> str:
    if platform.startswith("win"):
        return f"{STEM}.dll"
    if platform == "darwin":
        return f"lib{STEM}.dylib"
    return f"lib{STEM}.so"


def place_library(build_lib: Path, announce=None, *, platform=None) -> None:
    target = build_lib / "novelai_image_sdk" / native_name(platform or sys.platform)
    # Only the extension built from the single pyproject.toml Rust target is an
    # input. Never rename a generated .py or an unrelated build product.
    sources = [p for p in build_lib.glob(f"{STEM}.*")
               if p.is_file() and p.suffix in {".pyd", ".dll", ".so", ".dylib"}]
    if len(sources) > 1:
        raise RuntimeError(f"ambiguous native build outputs: {sources}")
    if sources:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(sources[0]), str(target))
        if announce:
            announce(f"placed {target}")
    elif not target.is_file():
        raise RuntimeError(f"missing native build output for {target.name} in {build_lib}")
