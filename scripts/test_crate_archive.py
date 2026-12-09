"""Package the SDK, then run its tests as an isolated consumer of that archive."""

import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
CRATE = "novelai-image-sdk"
GOLDEN = Path("fixtures/golden")
NOTICES = ("LICENSE", "NOTICE", "LICENSES/CC0-1.0.txt")


def files(directory: Path) -> dict[Path, bytes]:
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="novelai-crate-") as directory:
        work = Path(directory).resolve()
        if work.is_relative_to(ROOT):
            raise SystemExit("TMPDIR must be outside the repository for this test")
        # This command only creates the archive. The actual verification below
        # builds AND tests its contents, not files from a source checkout.
        subprocess.run(
            ["cargo", "package", "--locked", "--no-verify", "-p", CRATE, "--target-dir", work],
            cwd=ROOT, check=True,
        )
        archive, = (work / "package").glob("*.crate")
        with tarfile.open(archive) as package:
            package.extractall(work / "unpack", filter="data")
        unpacked = work / "unpack" / archive.stem
        manifest = tomllib.loads((unpacked / "Cargo.toml").read_text(encoding="utf-8"))
        if manifest["package"]["license"] != "MIT":
            raise SystemExit("Review the packaged SPDX license and corresponding notices")
        for name in NOTICES:
            if (unpacked / name).read_bytes() != (ROOT / name).read_bytes():
                raise SystemExit(f"Packaged license/notice differs from the repository: {name}")
        # Compare test sources as well as fixtures: automatic target discovery
        # otherwise silently skips an integration suite omitted from the crate.
        tests = files(ROOT / "crates" / CRATE / "tests")
        if not any(path.is_relative_to(GOLDEN) for path in tests):
            raise SystemExit("No golden fixtures to verify")
        if tests != files(unpacked / "tests"):
            raise SystemExit("Packaged test source or fixture names/bytes differ from the repository")
        # Unpacking removes rust-toolchain.toml. Select and check the manifest
        # MSRV explicitly; an already pinned standalone compiler also works.
        msrv = manifest["package"]["rust-version"]
        # A shared target can reuse an older binary for the same crate name
        # and version; never accept test outputs from another build.
        env = os.environ | {
            "RUSTUP_TOOLCHAIN": msrv,
            "CARGO_TARGET_DIR": str(work / "verify-target"),
            "CARGO_BUILD_BUILD_DIR": str(work / "verify-build"),
        }
        actual = subprocess.check_output(["rustc", "--version"], cwd=unpacked, env=env, text=True)
        if actual.split()[1] != msrv:
            raise SystemExit(f"Need rustc {msrv} to test packaged crate, found {actual.strip()}")
        # Do not add --tests: Cargo then ignores missing named --test targets.
        # Keep future discovered suites from the normalized manifest, too.
        targets = {"golden", "client_wiremock"} | {t["name"] for t in manifest.get("test", [])}
        selectors = [arg for target in sorted(targets) for arg in ("--test", target)]
        subprocess.run(
            ["cargo", "test", "--locked", "--all-features", "--lib", *selectors],
            cwd=unpacked, env=env, check=True,
        )


if __name__ == "__main__":
    main()
