"""Retag the built wheel for distribution.

The native artifact is a cdylib loaded through ctypes, not a CPython extension
module, so one wheel per platform serves every Python 3 version.
setuptools-rust still tags it with the building interpreter's ABI; this script
rewrites that to `py3-none`.

On macOS the interpreter that `actions/setup-python` installs is universal2, so
the wheel claims `macosx_*_universal2` while the Rust build only produced the
runner's own architecture. This script rewrites that to the arch actually built
(`arm64` or `x86_64`); a universal2 tag on a thin binary crashes on import.

The Linux platform tag is *not* handled here. PyPI rejects `linux_x86_64`, and
a compilable claim of manylinux has to be checked against the ELF symbols, so
the release workflow runs `auditwheel repair` afterwards.
"""

from __future__ import annotations

import platform
import subprocess
import sys
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"


def macos_arch_tag() -> str | None:
    """The macOS platform tag matching the binary this build produced."""
    if sys.platform != "darwin":
        return None
    machine = platform.machine().lower()
    arch = "arm64" if machine in {"arm64", "aarch64"} else "x86_64"
    version = platform.mac_ver()[0] or "11.0"
    major, minor = (version.split(".") + ["0"])[:2]
    return f"macosx_{major}_{minor}_{arch}"


def retag(wheel: Path) -> int:
    command = [
        sys.executable,
        "-m",
        "wheel",
        "tags",
        str(wheel),
        "--python-tag",
        "py3",
        "--abi-tag",
        "none",
    ]
    platform_tag = macos_arch_tag()
    if platform_tag is not None:
        command.extend(["--platform-tag", platform_tag])
    command.append("--remove")
    return subprocess.run(command, check=False).returncode


def main() -> int:
    wheels = sorted(DIST.glob("*.whl"))
    if not wheels:
        print("no wheel built", file=sys.stderr)
        return 1
    for wheel in wheels:
        if retag(wheel) != 0:
            return 1
    print("retagged:", ", ".join(sorted(p.name for p in DIST.glob("*.whl"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
