"""Call the real exported ABI in the clean glibc 2.28 loader, with no network."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import ctypes as c
import json
import sys


class Buffer(c.Structure):
    _fields_ = [("data", c.c_void_p), ("len", c.c_size_t), ("cap", c.c_size_t)]


def main(kind, path, expected):
    lib = c.CDLL(path)
    if kind == "kotlin":
        contract = lib.ffi_novelai_image_sdk_ffi_uniffi_contract_version
        contract.argtypes, contract.restype = [], c.c_uint32
        if not contract():
            raise ValueError("no UniFFI contract version")
    elif kind == "c":
        lib.nai_call.argtypes = [c.c_void_p, c.c_char_p, c.c_char_p, c.POINTER(Buffer)]
        lib.nai_call.restype = c.c_int32
        lib.nai_buffer_free.argtypes, lib.nai_buffer_free.restype = [c.POINTER(Buffer)], None
        out = Buffer()
        try:
            rc = lib.nai_call(None, b"version", b"{}", c.byref(out))
            if rc or not out.data or not out.len:
                raise ValueError("nai_call(version) returned no result")
            if json.loads(c.string_at(out.data, out.len)) != {"ok": True, "value": expected}:
                raise ValueError("native C version does not match the release")
        finally:
            lib.nai_buffer_free(c.byref(out))
    else:
        raise ValueError(f"unexpected ABI {kind}")


if __name__ == "__main__":
    main(*sys.argv[1:])
