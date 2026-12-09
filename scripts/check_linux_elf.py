"""Fail closed on architecture, DT_NEEDED and the GNU ELF version-needs table."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

ARCH = {"x86_64": (62, "ld-linux-x86-64.so.2"), "aarch64": (183, "ld-linux-aarch64.so.1")}
LIBC = {"libc.so.6", "libm.so.6", "libpthread.so.0", "libdl.so.2", "librt.so.1",
        "libutil.so.1", "libresolv.so.2"}
# EL8 system toolchain ABI. Unknown/private namespaces are not portable.
CEILINGS = {"GLIBC": (2, 28), "GCC": (8, 0, 0), "GLIBCXX": (3, 4, 25), "CXXABI": (1, 3, 11)}


def demand(ok, msg):
    if not ok:
        raise ValueError(msg)


def readelf(flag, path):
    p = subprocess.run(["readelf", "-W", flag, str(path)], capture_output=True, text=True,
                       env={**os.environ, "LC_ALL": "C"}, check=True)
    demand(not p.stderr.strip(), p.stderr)
    return p.stdout


def check(arch, path):
    em, loader = ARCH[arch]
    with path.open("rb") as f:
        header = f.read(64)
    demand(header.startswith(b"\x7fELF\x02\x01\x01") and len(header) == 64,
           "not a little-endian 64-bit ELF object")
    demand(struct.unpack_from("<HH", header, 16) == (3, em), f"not an {arch} shared object")
    dynamic = readelf("-d", path)
    demand(not re.search(r"\((?:RPATH|RUNPATH|AUDIT|DEPAUDIT|AUXILIARY|FILTER)\)", dynamic),
           "unexpected loader path or dependency override")
    segments = readelf("-l", path)
    demand("INTERP" not in segments and re.search(r"^\s*DYNAMIC\s", segments, re.M)
           and re.search(r"^\s*LOAD\s", segments, re.M), "expected a loadable shared library")
    # Packed relative relocations require glibc 2.36 even if incorrectly
    # emitted without the GLIBC_ABI_DT_RELR version dependency.
    demand("(RELR)" not in dynamic, "DT_RELR is not supported by glibc 2.28")
    needed = set(re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", dynamic))
    demand("libc.so.6" in needed and not (needed - LIBC - {loader, "libgcc_s.so.1", "libstdc++.so.6"}),
           f"unexpected dynamic dependencies: {sorted(needed)}")
    versions = readelf("-V", path)
    parts = re.split(r"^Version needs section '\.gnu\.version_r' contains (\d+) entr(?:y|ies):\s*$",
                     versions, flags=re.M)
    demand(len(parts) == 3, "missing or ambiguous GNU version-needs section")
    counts = re.findall(r"\(VERNEEDNUM\)\s+(\d+)\s*$", dynamic, flags=re.M)
    demand(counts == [parts[1]] and "(VERNEED)" in dynamic, "inconsistent DT_VERNEED metadata")
    groups = re.split(r"^\s*(?:0x)?[0-9a-f]+: Version: 1\s+File: (\S+)\s+Cnt: (\d+)\s*$",
                      parts[2], flags=re.M)
    demand((len(groups) - 1) == 3 * int(parts[1]), "unparsed version-needed file")
    seen = []
    for lib, count, body in zip(groups[1::3], groups[2::3], groups[3::3]):
        demand(lib in needed, f"unused version provider {lib}")
        records = re.findall(r"^\s*(?:0x)?[0-9a-f]+:\s+Name: (\S+)\s+Flags: (\S+)\s+Version: \d+\s*$",
                             body, flags=re.M)
        demand(len(records) == int(count) > 0, f"unparsed version needed from {lib}")
        expected = ({"GCC"} if lib == "libgcc_s.so.1" else
                    {"CXXABI", "GLIBCXX"} if lib == "libstdc++.so.6" else {"GLIBC"})
        for name, flag in records:
            m = re.fullmatch(r"(GLIBC|GCC|GLIBCXX|CXXABI)_(\d+(?:\.\d+)+)", name)
            demand(m and m[1] in expected and flag in {"none", "WEAK"}, f"unknown {lib}: {name}/{flag}")
            version = tuple(map(int, m[2].split(".")))
            demand(version <= CEILINGS[m[1]], f"{lib} needs {name} ({flag}), exceeds EL8 baseline")
            if m[1] == "GLIBC" and flag == "none":
                seen.append(version)
    demand(seen, "no required GLIBC versions")
    print(f"{path.name}: {arch}, max hard GLIBC {'.'.join(map(str,max(seen)))}, NEEDED {sorted(needed)}")


if __name__ == "__main__":
    check(sys.argv[1], Path(sys.argv[2]))
