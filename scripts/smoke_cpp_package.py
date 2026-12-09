"""Compile a consumer of the unpacked release tarball and run it without SDK paths."""
import argparse
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    smoke = Path(__file__).resolve().parents[1] / "bindings/cpp/tests/smoke.cpp"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        with tarfile.open(args.archive, "r:gz") as archive:
            archive.extractall(root / "sdk", filter="data")
        (root / "smoke.cpp").write_bytes(smoke.read_bytes())
        (root / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.20)\nproject(consumer LANGUAGES CXX)\n"
            "add_subdirectory(sdk)\nadd_executable(smoke smoke.cpp)\n"
            "target_link_libraries(smoke PRIVATE novelai::novelai_image_sdk)\n"
            "novelai_deploy_runtime(smoke)\n", encoding="utf-8")
        subprocess.run(["cmake", "-S", root, "-B", root / "build"], check=True)
        subprocess.run(["cmake", "--build", root / "build", "--config", "Release"], check=True)
        exe, = (root / "build").rglob("smoke.exe")
        assert (exe.parent / "novelai_image_sdk_c.dll").is_file(), "DLL was not deployed"
        # Only the OS itself is available via PATH. The executable must find
        # the copied SDK DLL even when launched from another working directory.
        subprocess.run([exe], cwd=root, check=True,
                       env={**os.environ, "PATH": str(Path(os.environ["SystemRoot"]) / "System32")})


if __name__ == "__main__":
    main()
