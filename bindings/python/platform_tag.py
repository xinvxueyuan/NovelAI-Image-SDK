"""The macOS wheel tag for the binary this build produced.

`setup.py` and `scripts/retag_wheel.py` both need it, and a divergence between
them would publish a wheel the build never intended, so it lives in one place.

Two details matter:

* The interpreter from `actions/setup-python` is universal2 while the Rust
  cdylib is built for the runner's own architecture, so the tag must name that
  architecture (`arm64` / `x86_64`). `macosx_*_universal2` on a thin binary
  crashes on import on the other architecture.
* The version is the deployment target the Rust build produced, not the OS of
  the runner. `platform.mac_ver()` on a `macos-26` runner reports `26.0`, and a
  `macosx_26_0_*` tag would tell pip that the wheel is unusable on macOS 12–25
  even though the dylib declares `minos` 11.0 (arm64) / 10.12 (x86_64).
* Any macOS >= 11 tag must use minor `0`, because `packaging.tags` only
  generates `macosx_<major>_0_*` for those versions.
"""

from __future__ import annotations

import platform
import sys

#: The oldest macOS the SDK supports (`platforms` in `bindings/swift/Package.swift`).
MACOS_MIN_VERSION = (11, 0)


def macos_arch_tag() -> str | None:
    """`macosx_<major>_0_<arch>` on macOS, `None` on every other platform."""
    if sys.platform != "darwin":
        return None
    machine = platform.machine().lower()
    arch = "arm64" if machine in {"arm64", "aarch64"} else "x86_64"
    return f"macosx_{MACOS_MIN_VERSION[0]}_0_{arch}"
