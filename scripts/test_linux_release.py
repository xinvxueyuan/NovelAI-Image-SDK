"""Host-native ELF fixture tests; no registry or remote data is required."""
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
import platform
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from check_linux_elf import check
from kotlin_release_jar import check as check_jar


class LinuxRelease(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.arch = platform.machine()

    def library(self, code, name="smoke.so", extra=()):
        file = self.root / name
        subprocess.run(["cc", "-shared", "-fPIC", "-x", "c", "-", *extra, "-o", str(file)],
                       input=code, text=True, check=True)
        return file

    def test_uses_version_needs_not_arbitrary_strings(self):
        file = self.library('#include <stdio.h>\nint smoke(void){return puts("GLIBC_99.99");}')
        check(self.arch, file)
        other = "aarch64" if self.arch == "x86_64" else "x86_64"
        with self.assertRaisesRegex(ValueError, "shared object"):
            check(other, file)

    def test_no_libc_and_undeclared_dependency(self):
        helper = self.library("int other(void){return 5;}", "libother.so")
        with self.assertRaisesRegex(ValueError, "dependencies"):
            check(self.arch, helper)
        file = self.library('#include <stdio.h>\nextern int other(void); int f(void){return puts("x")+other();}',
                            extra=(f"-L{self.root}", "-lother"))
        with self.assertRaisesRegex(ValueError, "dependencies"):
            check(self.arch, file)

    def test_new_glibc_requirement(self):
        # close_range was introduced in glibc 2.34 (host test, not the EL8 image).
        file = self.library("#define _GNU_SOURCE\n#include <unistd.h>\nint f(void){return close_range(3,9,0);}")
        with self.assertRaisesRegex(ValueError, "exceeds EL8"):
            check(self.arch, file)

    def test_rpath_is_rejected(self):
        file = self.library('#include <stdio.h>\nint f(void){return puts("x");}', extra=("-Wl,-rpath,/build",))
        with self.assertRaisesRegex(ValueError, "loader path"):
            check(self.arch, file)

    def test_jar_compares_bytes(self):
        file = self.root / "sdk.so"
        file.write_bytes(b"expected")
        jar = self.root / "runtime.jar"
        name = "linux-arm64/sdk.so"
        with ZipFile(jar, "w") as archive:
            archive.writestr(name, b"expected")
        check_jar({name: file}, jar)
        file.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "differs"):
            check_jar({name: file}, jar)


if __name__ == "__main__":
    unittest.main()
