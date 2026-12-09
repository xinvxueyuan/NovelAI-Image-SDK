"""Plan immutable GitHub Release assets before any upload; verify hashes after it."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWIFT = "NovelAIImageSDK.xcframework.zip"
NATIVE = {"win-x64": "dll", "linux-x64": "so", "linux-arm64": "so",
          "mac-arm64": "dylib", "mac-x64": "dylib"}
NODE = ("win32-x64-msvc", "linux-x64-gnu", "linux-arm64-gnu", "darwin-arm64", "darwin-x64")
WHEELS = ("win_amd64", "macosx_11_0_arm64", "macosx_11_0_x86_64", "manylinux_2_28_x86_64")


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def checked(*args):
    return subprocess.check_output(args, text=True)


def native_name(platform):
    return f"novelai_image_sdk_c-{platform}.{NATIVE[platform]}"


def collect(folder, version):
    paths = [
        *folder.glob("wheel-*/*.whl"),
        *folder.glob("node-*/*.node"),
        *folder.glob("swift/*.zip"),
        *folder.glob("csharp-package/*.nupkg"),
        *folder.glob("c-packages/*"),
    ]
    files = {p.name: p for p in paths if p.is_file()}
    if len(files) != len(paths):
        raise ValueError("duplicate release asset name or non-file artifact")
    required = {SWIFT, f"NovelAiImageSdk.{version}.nupkg",
                f"novelai-image-sdk-cpp-{version}.tar.gz", "novelai_image_sdk_c-win-x64.lib",
                *(native_name(k) for k in NATIVE),
                *(f"novelai_image_ffi_napi.{k}.node" for k in NODE)}
    for platform in WHEELS:
        prefix = f"novelai_image_sdk-{version}-py3-none-"
        matches = [n for n in files if n.startswith(prefix) and n.endswith(".whl")
                   and platform in n[len(prefix):-4].split(".")]
        if len(matches) != 1:
            raise ValueError(f"expected exactly one {platform} wheel; got {matches}")
        required.add(matches[0])
    if set(files) != required:
        raise ValueError(f"missing assets: {required - files.keys()}; unexpected: {files.keys() - required}")
    return files


def verify_pins(digests, version):
    # The Go module tag is created *after* the release. Its checksums, not
    # necessarily the ones on the release commit, are immutable consumer pins.
    ref = f"refs/tags/bindings/go/v{version}"
    status = subprocess.run(["git", "show-ref", "--verify", "--quiet", ref]).returncode
    if status == 0:
        pins = json.loads(checked("git", "show", f"{ref}:bindings/go/checksums.json"))
        if set(pins) != set(NATIVE):
            raise ValueError(f"incomplete checksum manifest at {ref}")
        for platform, pin in pins.items():
            if digests[native_name(platform)] != pin:
                raise ValueError(f"{platform} differs from immutable {ref}")
    elif status != 1:
        raise ValueError(f"unable to check {ref}")
    manifest = (ROOT / "bindings/swift/Package.swift").read_text(encoding="utf-8")
    expected = re.search(r'^\s*checksum:\s*"([a-f0-9]{64})"', manifest, re.MULTILINE)
    if not expected or expected[1] != digests[SWIFT]:
        raise ValueError(f"{SWIFT} differs from Package.swift")


def remote_inventory(tag):
    # An auth, rate, or transport failure is not evidence that a release is missing.
    show = subprocess.run(
        ["gh", "api", f"repos/{{owner}}/{{repo}}/releases/tags/{tag}"],
        capture_output=True, text=True)
    if show.returncode:
        if re.search(r"\bHTTP 404\b", show.stderr):
            return None
        raise RuntimeError(f"cannot inspect GitHub release: {show.stderr.strip()}")
    release = json.loads(show.stdout)
    if release["draft"]:
        raise ValueError(f"release {tag} is a draft; inspect it before resuming")
    pages = json.loads(checked("gh", "api", "--paginate", "--slurp",
                              f"repos/{{owner}}/{{repo}}/releases/{release['id']}/assets?per_page=100"))
    return {asset["name"]: asset for page in pages for asset in page}


def missing_assets(digests, inventory):
    if inventory is None:
        return sorted(digests)
    missing = []
    for name, digest in sorted(digests.items()):
        if name not in inventory:
            missing.append(name)
            continue
        asset = inventory[name]
        if asset.get("state") != "uploaded" or asset.get("digest") != f"sha256:{digest}":
            raise ValueError(f"existing {name} does not match this build; leave it untouched")
    return missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preview", "check", "publish"))
    parser.add_argument("version")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    tag = "v" + args.version
    files = collect(args.folder, args.version)
    digests = {name: sha(path) for name, path in files.items()}
    if args.mode == "preview":
        print(f"validated {len(files)} local artifacts; no release access or writes")
        return
    verify_pins(digests, args.version)
    inventory = remote_inventory(tag)
    missing = missing_assets(digests, inventory)
    print(f"{len(files)} local files verified; {len(missing)} not on release {tag}")
    if args.mode == "check":
        return
    if inventory is None:
        subprocess.run(["gh", "release", "create", tag, "--verify-tag", "--title", tag,
                        "--notes-file", f"release-notes/{args.version}.json",
                        *(str(files[n]) for n in missing)], check=True)
    elif missing:
        # gh rejects a conflicting name by default, including one introduced
        # after the inventory read. Never delete or overwrite an existing asset.
        subprocess.run(["gh", "release", "upload", tag,
                        *(str(files[n]) for n in missing)], check=True)
    if missing_assets(digests, remote_inventory(tag)):
        raise ValueError("incomplete published release")
    print(f"Verified GitHub's uploaded SHA-256 digest for all {len(files)} assets.")


if __name__ == "__main__":
    main()
