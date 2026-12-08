"""Make a Mach-O static archive reproducible across builds.

`rustc` names every codegen unit `<crate>.<cgu-hash>.rcgu.o`, and the CGU hash
is different in every build of the same source. The object contents are
identical, so only the member *name* has to be rewritten, with the same length
and the same NUL padding: the member headers stay the same size and the symbol
table (which stores offsets, not names) stays valid.

The Swift release job commits the XCFramework checksum to `Package.swift`
before the tag exists, so the archive it packs must be reproducible. Without
this rewrite, two runs a few minutes apart produce different checksums.

Usage:

    python3 scripts/normalize_archive_names.py target/universal-macos.a
"""

from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

AR_MAGIC = b"!<arch>\n"
THIN_MAGIC = b"!<thin>\n"
FAT_MAGIC = 0xCAFEBABE
FAT_MAGIC_64 = 0xCAFEBABF
HEADER_SIZE = 60
NAME_FIELD = slice(0, 16)
SIZE_FIELD = slice(48, 58)
HEADER_MAGIC = b"`\n"
RCGU_NAME = re.compile(rb"\.([0-9a-z]{4,32})\.rcgu\.o$")


def fat_slices(data: bytes, path: Path) -> list[tuple[int, int]]:
    """`(offset, size)` of every archive in a plain or universal file."""
    if data.startswith(AR_MAGIC):
        return [(0, len(data))]
    if data.startswith(THIN_MAGIC):
        raise SystemExit(f"{path}: thin archives are not supported")
    if len(data) < 8:
        raise SystemExit(f"{path}: too short to be an archive")

    magic, count = struct.unpack(">II", data[:8])
    if magic == FAT_MAGIC:
        entry_size, unpack = 20, ">IIIII"
    elif magic == FAT_MAGIC_64:
        entry_size, unpack = 32, ">IIQQII"
    else:
        raise SystemExit(f"{path}: not an ar or universal archive (magic {magic:#x})")

    slices = []
    for index in range(count):
        offset = 8 + index * entry_size
        entry = data[offset : offset + entry_size]
        if len(entry) != entry_size:
            raise SystemExit(f"{path}: truncated universal header")
        fields = struct.unpack(unpack, entry)
        start, size = fields[2], fields[3]
        if start + size > len(data):
            raise SystemExit(f"{path}: slice {index} runs past the end of the file")
        slices.append((start, size))
    return slices


def fixed_name(raw: bytes) -> bytes:
    """Zero the CGU hash in a member name, preserving its encoded length."""
    name = raw.rstrip(b"\x00")
    padding = raw[len(name) :]
    match = RCGU_NAME.search(name)
    if match is None:
        return raw
    start, end = match.span(1)
    renamed = name[:start] + b"0" * (end - start) + name[end:]
    return renamed + padding


def rewrite_slice(data: bytearray, start: int, end: int) -> int:
    """Rewrite every member header in one archive; return how many changed."""
    position = start + len(AR_MAGIC)
    renamed = 0
    while position + HEADER_SIZE <= end:
        header = bytes(data[position : position + HEADER_SIZE])
        if header[58:60] != HEADER_MAGIC:
            raise SystemExit(f"bad member header at {position:#x}")
        raw_name = header[NAME_FIELD].decode("latin1").rstrip()
        size = int(header[SIZE_FIELD].decode("ascii").strip() or "0")

        if raw_name.startswith("#1/"):
            name_size = int(raw_name[3:])
            name_start = position + HEADER_SIZE
            name = bytes(data[name_start : name_start + name_size])
            if len(name) != name_size:
                raise SystemExit(f"truncated member name at {position:#x}")
            replacement = fixed_name(name)
            if replacement != name:
                data[name_start : name_start + name_size] = replacement
                renamed += 1
            body = name_start + name_size
            size -= name_size
        else:
            replacement = fixed_name(header[NAME_FIELD])
            if replacement != header[NAME_FIELD]:
                data[position : position + 16] = replacement
                renamed += 1
            body = position + HEADER_SIZE

        position = body + size
        if position % 2:
            position += 1

    if end - position not in (0, 1):
        raise SystemExit(f"archive member sizes do not add up ({position:#x} != {end:#x})")
    return renamed


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    for argument in argv:
        path = Path(argument)
        data = bytearray(path.read_bytes())
        renamed = 0
        for start, size in fat_slices(bytes(data), path):
            renamed += rewrite_slice(data, start, start + size)
        if renamed:
            path.write_bytes(bytes(data))
        print(f"{path}: normalized {renamed} codegen-unit member name(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
