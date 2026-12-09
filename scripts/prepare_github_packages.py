"""Select a formal release and stage immutable GitHub Packages mirror inputs."""

import argparse
import json
import re
import shutil
import subprocess
import tarfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from release_assets import collect, missing_assets, remote_inventory, sha

ARTIFACT = "novelai-image-sdk"
MAVEN = "https://repo.maven.apache.org/maven2/io/github/xinvxueyuan/novelai-image-sdk"
CRATES = "https://crates.io/api/v1/crates/novelai-image-sdk"
VERSION_RE = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def resolve_run(run, repo, upstream=None):
    tag = run.get("head_branch") or ""
    if (
        run.get("path", "").split("@", 1)[0] != ".github/workflows/release.yml"
        or run.get("event") != "push"
        or run.get("status") != "completed"
        or run.get("conclusion") != "success"
        or run.get("repository", {}).get("full_name", "").lower() != repo.lower()
        or (run.get("head_repository") or {}).get("full_name", "").lower() != repo.lower()
        or not tag.startswith("v")
        or not VERSION_RE.fullmatch(tag[1:])
        or not re.fullmatch("[0-9a-f]{40}", run.get("head_sha") or "")
    ):
        raise ValueError("not a successful release tag push in this repository")
    if upstream is not None and tag != upstream:
        raise ValueError(f"requested {upstream} but run built {tag}")
    return tag, run["head_sha"]


def choose_run(args):
    if not re.fullmatch(r"[1-9][0-9]*", args.run_id):
        raise ValueError("invalid Actions run ID")
    if args.version and not VERSION_RE.fullmatch(args.version):
        raise ValueError("invalid version")
    data = json.loads(command("gh", "api", f"repos/{args.repo}/actions/runs/{args.run_id}"))
    tag, commit = resolve_run(data, args.repo, "v" + args.version if args.version else None)
    if command("git", "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}") != commit:
        raise ValueError("upstream release run does not match the current tag")
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, "origin/main"], check=True)
    if not remote_inventory(tag):
        raise ValueError("public GitHub Release is missing its assets")
    with args.output.open("a", encoding="utf-8") as output:
        output.write(f"tag={tag}\nversion={tag[1:]}\nsha={commit}\nrun-id={args.run_id}\n")


def fetch(url, dest=None, delays=(5, 10, 20)):
    delays = (*delays, None)
    request = Request(url, headers={"User-Agent": "NovelAI-Image-SDK GitHub Packages workflow"})
    for delay in delays:
        try:
            with urlopen(request, timeout=90) as response:
                if dest is None:
                    return response.read(1_000_000)
                with dest.open("wb") as file:
                    shutil.copyfileobj(response, file)
                return None
        except HTTPError as error:
            if delay is None or error.code not in {404, 429, 500, 502, 503, 504}:
                raise
        except (URLError, TimeoutError):
            if delay is None:
                raise
        # Mirrors sometimes expose the published version a little later.
        time.sleep(delay)


def verify_file(path, expected):
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or sha(path) != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")


def stage_crate(artifacts, version, revision):
    directory = artifacts / "rust-crate"
    directory.mkdir()
    output = directory / f"{ARTIFACT}-{version}.crate"
    metadata = json.loads(fetch(f"{CRATES}/{version}"))["version"]
    if metadata["num"] != version or metadata["yanked"]:
        raise ValueError("expected a published, non-yanked crate version")
    fetch(f"{CRATES}/{version}/download", output)
    verify_file(output, metadata["checksum"])
    verify_crate_revision(output, version, revision)


def verify_crate_revision(archive, version, revision):
    member_name = f"{ARTIFACT}-{version}/.cargo_vcs_info.json"
    with tarfile.open(archive, "r:gz") as package:
        members = [member for member in package if member.name == member_name]
        if len(members) != 1 or not members[0].isfile() or members[0].size > 4096:
            raise ValueError("crate is missing unique Cargo VCS metadata")
        meta = json.load(package.extractfile(members[0]))
    git = meta.get("git", {})
    if (git.get("sha1") != revision or git.get("dirty", False) is not False
            or meta.get("path_in_vcs") != "crates/novelai-image-sdk"):
        raise ValueError("published crate was not packaged from the exact clean release revision")


def stage_maven(artifacts, version):
    directory = artifacts / "native-maven"
    directory.mkdir()
    jar = f"{ARTIFACT}-{version}.jar"
    source = artifacts / "kotlin-jar" / "build" / "libs" / jar
    # Backfill takes the exact published Maven POM. Its paired Central JAR
    # must match the original release's tested and sealed Actions artifact.
    for name in (jar, f"{ARTIFACT}-{version}.pom"):
        url = f"{MAVEN}/{version}/{name}"
        path = directory / name
        fetch(url, path, delays=(15, 30, 60, 60, 60, 60))
        expect = fetch(url + ".sha256", delays=(15, 30, 60, 60, 60, 60)).decode("ascii").strip()
        verify_file(path, expect)
        if name == jar and sha(source) != expect:
            raise ValueError("Maven Central JAR differs from the verified Actions artifact")


def make_manifest(directory, paths):
    contents = "".join(f"{sha(path)}  {path.name}\n" for path in paths)
    (directory / "SHA256SUMS").write_text(contents, encoding="ascii", newline="\n")


def stage(args):
    files = collect(args.artifacts, args.version)
    inventory = remote_inventory("v" + args.version)
    if inventory is None or missing_assets({name: sha(path) for name, path in files.items()}, inventory):
        raise ValueError("published release assets are incomplete or differ from Actions")
    packs = args.artifacts / "npm-release-tarballs"
    subprocess.run(["sha256sum", "--check", "--strict", "SHA256SUMS"], cwd=packs, check=True)
    stage_crate(args.artifacts, args.version, args.revision)
    directory = args.artifacts / "csharp-package"
    make_manifest(directory, [directory / f"NovelAiImageSdk.{args.version}.nupkg"])


def maven(args):
    stage_maven(args.artifacts, args.version)
    directory = args.artifacts / "native-maven"
    make_manifest(directory, sorted(directory.iterdir()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True)
    select = modes.add_parser("resolve")
    select.set_defaults(handler=choose_run)
    select.add_argument("--run-id", required=True)
    select.add_argument("--repo", required=True)
    select.add_argument("--version", default="")
    select.add_argument("--output", type=Path, required=True)
    prepare = modes.add_parser("stage")
    prepare.set_defaults(handler=stage)
    prepare.add_argument("artifacts", type=Path)
    prepare.add_argument("version")
    prepare.add_argument("revision")
    maven_input = modes.add_parser("maven")
    maven_input.set_defaults(handler=maven)
    maven_input.add_argument("artifacts", type=Path)
    maven_input.add_argument("version")
    args = parser.parse_args()
    if not VERSION_RE.fullmatch(args.version) and args.handler is not choose_run:
        raise ValueError("invalid version")
    args.handler(args)


if __name__ == "__main__":
    main()
