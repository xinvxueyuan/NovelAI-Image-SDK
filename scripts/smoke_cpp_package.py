"""Test both public CMake integration paths with a release archive, not the checkout."""
import argparse
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import tomllib

REPO = Path(__file__).resolve().parents[1]
HEADER = "cmake_minimum_required(VERSION 3.20)\nproject(consumer LANGUAGES CXX)\n"
TARGET = """
add_executable(smoke smoke.cpp)
target_link_libraries(smoke PRIVATE novelai::novelai_image_sdk)
novelai_deploy_runtime(smoke)
set_target_properties(smoke PROPERTIES RUNTIME_OUTPUT_DIRECTORY "$<1:${CMAKE_BINARY_DIR}/bin>")
"""


def configure(source, build, *args):
    subprocess.run(["cmake", "-S", source, "-B", build, "-DCMAKE_BUILD_TYPE=Release", *args], check=True)


def build_and_run(source, build, root, version):
    (source / "smoke.cpp").write_bytes((REPO / "bindings/cpp/tests/smoke.cpp").read_bytes())
    configure(source, build)
    subprocess.run(["cmake", "--build", build, "--config", "Release"], check=True)
    exe = build / "bin" / ("smoke.exe" if os.name == "nt" else "smoke")
    env = {key: value for key, value in os.environ.items()
           if key not in {"NOVELAI_SDK_LIBRARY", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"}}
    if os.name == "nt":
        if not (exe.parent / "novelai_image_sdk_c.dll").is_file():
            raise RuntimeError("the SDK DLL was not deployed beside the consumer")
        # os.environ normalizes Windows keys; the copied dict does not.
        env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    result = subprocess.run([exe], cwd=root, check=True, stdout=subprocess.PIPE, text=True, env=env)
    print(result.stdout, end="")
    if f"version={version}" not in result.stdout.splitlines():
        raise RuntimeError(f"consumer did not load the expected {version} native library")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with (REPO / "Cargo.toml").open("rb") as manifest:
        version = tomllib.load(manifest)["workspace"]["package"]["version"]
    if args.archive.name != f"novelai-image-sdk-cpp-{version}.tar.gz":
        raise ValueError(f"archive name does not match workspace {version}: {args.archive.name}")
    numeric = version.split("-", 1)[0].split("+", 1)[0]
    major, minor, patch = map(int, numeric.split("."))
    # A prior patch is the important 0.x case: AnyNewerVersion/SameMajorVersion
    # would incorrectly accept it. Test a future patch too, including for x.y.0.
    wrong = {f"{major}.{minor}.{patch + 1}"}
    if patch:
        wrong.add(f"{major}.{minor}.{patch - 1}")
    elif minor:
        wrong.add(f"{major}.{minor - 1}.0")

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        subdir = root / "subdir"
        sdk = subdir / "sdk"
        with tarfile.open(args.archive, "r:gz") as archive:
            archive.extractall(sdk, filter="data")
        (subdir / "CMakeLists.txt").write_text(HEADER + f"""
add_subdirectory(sdk)
get_directory_property(sdk_version DIRECTORY sdk DEFINITION PROJECT_VERSION)
if(NOT sdk_version STREQUAL "{numeric}")
    message(FATAL_ERROR "unexpected SDK project version: ${{sdk_version}}")
endif()
""" + TARGET, encoding="utf-8")
        build_and_run(subdir, root / "subdir-build", root, version)

        prefix = root / "initial-prefix"
        subprocess.run(["cmake", "--install", root / "subdir-build", "--config", "Release",
                        "--prefix", prefix], check=True)
        moved = root / "relocated prefix"
        prefix.rename(moved)
        # Old archive and install paths no longer exist; no fallback to them.
        sdk.rename(root / "old-source")
        installed = root / "installed-consumer"
        installed.mkdir()
        selectors = f'CONFIG PATHS "{moved.as_posix()}" NO_DEFAULT_PATH'
        # Config files for prereleases must not masquerade as stable packages.
        if version != numeric:
            wrong.add(numeric)
        checks = ""
        for bad in sorted(wrong):
            for exact in ("", " EXACT"):
                checks += f"""
find_package(novelai-image-sdk {bad}{exact} QUIET {selectors})
if(novelai-image-sdk_FOUND)
    message(FATAL_ERROR "installed package unexpectedly matched {bad}{exact}")
endif()
"""
        pin = f" {version} EXACT" if version == numeric else ""
        (installed / "CMakeLists.txt").write_text(HEADER + checks + f"""
find_package(novelai-image-sdk{pin} REQUIRED {selectors})
if(NOT "${{novelai-image-sdk_VERSION}}" STREQUAL "{version}")
    message(FATAL_ERROR "unexpected installed version: ${{novelai-image-sdk_VERSION}}")
endif()
""" + TARGET, encoding="utf-8")
        build_and_run(installed, root / "installed-build", root, version)


if __name__ == "__main__":
    main()
