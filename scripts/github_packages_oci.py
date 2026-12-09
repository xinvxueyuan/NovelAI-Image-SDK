"""Build a reproducible ORAS-pullable OCI layout; optionally publish its one numeric release tag."""
import argparse
import gzip
import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
from pathlib import Path, PurePosixPath

from release_assets import NATIVE, SWIFT, WHEELS, native_name

IMAGE = "application/vnd.oci.image.manifest.v1+json"
INDEX = "application/vnd.oci.image.index.v1+json"
EMPTY = "application/vnd.oci.empty.v1+json"
VENDOR = "application/vnd.novelai-image-sdk."
ANNOTATION = "org.opencontainers.image."
GO_PATH = "github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(version, repository, checksum):
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?",
                        version, re.ASCII) or len(version) > 128:
        raise ValueError("an exact semver representable as an OCI tag is required (no latest, 'v' or '+')")
    if not re.fullmatch(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*/[A-Za-z0-9]+(?:[-._][A-Za-z0-9]+)*", repository):
        raise ValueError("expected owner/repository")
    if not re.fullmatch(r"[a-f0-9]{64}", checksum):
        raise ValueError("expected an independently verified crates.io SHA-256")


def git(source, *args):
    return subprocess.check_output(["git", "-C", str(source), *args])


def source_revision(source, version):
    rev = git(source, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    tag = git(source, "rev-parse", "--verify", f"refs/tags/v{version}^{{commit}}").decode().strip()
    if rev != tag:
        raise ValueError("source checkout HEAD differs from the exact release tag")
    manifest = tomllib.loads(git(source, "show", f"{rev}:Cargo.toml").decode())
    if manifest["workspace"]["package"]["version"] != version:
        raise ValueError("release tag differs from Cargo.toml version")
    return rev


def inventory(artifacts, version):
    """Use only the groups mirrored to GHCR. Reject ambiguous, extra or missing payloads inside them."""
    files = {}
    for group in [*artifacts.glob("wheel-*"), artifacts / "swift", artifacts / "c-packages", artifacts / "rust-crate"]:
        if not group.is_dir() or group.is_symlink():
            raise ValueError(f"not a regular artifact directory: {group}")
        children = list(group.iterdir())
        if group.name.startswith("wheel-") and (len(children) != 1 or not children[0].name.endswith(".whl")):
            raise ValueError(f"expected one wheel in {group}")
        for file in children:
            if not file.is_file() or file.is_symlink() or file.name in files or not file.stat().st_size:
                raise ValueError(f"duplicate, empty or non-regular release file: {file}")
            files[file.name] = file

    crate = f"novelai-image-sdk-{version}.crate"
    cpp = f"novelai-image-sdk-cpp-{version}.tar.gz"
    required = {crate: "rust-crate", SWIFT: "swift", cpp: "c-packages", "novelai_image_sdk_c-win-x64.lib": "c-packages",
                **{native_name(p): "c-packages" for p in NATIVE}}
    wheel_names = set()
    prefix = f"novelai_image_sdk-{version}-py3-none-"
    for platform in WHEELS:
        hits = [n for n in files if n.startswith(prefix) and n.endswith(".whl") and
                platform in n[len(prefix):-4].split(".") and re.fullmatch(r"[a-zA-Z0-9_.-]+", n)]
        if len(hits) != 1 or hits[0] in wheel_names or not files[hits[0]].parent.name.startswith("wheel-"):
            raise ValueError(f"expected one distinct {platform} wheel")
        wheel_names.add(hits[0])
    if set(files) != set(required) | wheel_names or any(files[n].parent.name != g for n, g in required.items()):
        raise ValueError("incomplete or unexpected files in SDK OCI artifact groups")
    return files


def go_archive(output, source, rev, pins):
    """Read tagged Git blobs, never untracked files. Replace only pins (the Go release tag is made later)."""
    src = {}
    for entry in git(source, "ls-tree", "-rz", f"{rev}:bindings/go").split(b"\0"):
        if not entry:
            continue
        meta, raw = entry.split(b"\t", 1)
        mode, kind, oid = meta.split()
        name = raw.decode()
        if (kind != b"blob" or mode != b"100644" or not re.fullmatch(r"[\w./-]+", name, re.ASCII) or
                any(part in {"", ".", ".."} for part in name.split("/"))):
            raise ValueError(f"unexpected Go source entry: {name}")
        src[name] = git(source, "cat-file", "blob", oid.decode())
    if not {"go.mod", "go.sum", "checksums.json", "native.go"} <= src.keys():
        raise ValueError("incomplete tagged Go module")
    if "module " + GO_PATH not in src["go.mod"].decode().splitlines():
        raise ValueError("unexpected Go module path")
    src["checksums.json"] = (json.dumps(pins, sort_keys=True, indent=2) + "\n").encode()
    if "LICENSE" not in src:
        src["LICENSE"] = git(source, "show", f"{rev}:LICENSE")
    with output.open("xb") as file, gzip.GzipFile(filename="", mode="wb", mtime=0, compresslevel=0, fileobj=file) as gz:
        with tarfile.open(mode="w|", fileobj=gz, format=tarfile.GNU_FORMAT) as tar:
            for name, payload in sorted(src.items()):
                info = tarfile.TarInfo("go/" + name)
                info.size, info.mode = len(payload), 0o644
                tar.addfile(info, io.BytesIO(payload))


def verify_payloads(files, pins, source, rev, version, crate_checksum):
    crate = files[f"novelai-image-sdk-{version}.crate"]
    if file_hash(crate) != crate_checksum:
        raise ValueError("Rust .crate differs from crates.io checksum")
    manifest = git(source, "show", f"{rev}:bindings/swift/Package.swift").decode()
    checksums = re.findall(r'^\s*checksum:\s*"([a-f0-9]{64})"', manifest, re.MULTILINE)
    if checksums != [file_hash(files[SWIFT])]:
        raise ValueError("XCFramework differs from the tagged Package.swift")
    ref = f"refs/tags/bindings/go/v{version}"
    rc = subprocess.run(["git", "-C", str(source), "show-ref", "--verify", "--quiet", ref]).returncode
    if rc == 0 and json.loads(git(source, "show", f"{ref}:bindings/go/checksums.json")) != pins:
        raise ValueError("C libraries differ from immutable Go module tag")
    if rc not in (0, 1):
        raise RuntimeError("unable to inspect Go module tag")
    members = {}
    for p, ext in NATIVE.items():
        filename = ("novelai_image_sdk_c." if p == "win-x64" else "libnovelai_image_sdk_c.") + ext
        members[f"lib/{p}/{filename}"] = pins[p]
    members["lib/win-x64/novelai_image_sdk_c.dll.lib"] = file_hash(files["novelai_image_sdk_c-win-x64.lib"])
    seen = set()
    with tarfile.open(files[f"novelai-image-sdk-cpp-{version}.tar.gz"], "r:gz") as tar:
        for member in tar:
            name = str(PurePosixPath(member.name))
            if name not in members:
                continue
            if not member.isfile() or name in seen:
                raise ValueError(f"invalid or duplicate C++ native member: {name}")
            with tar.extractfile(member) as data:
                if hashlib.file_digest(data, "sha256").hexdigest() != members[name]:
                    raise ValueError(f"C++ archive contains a different {name}")
            seen.add(name)
    if seen != members.keys():
        raise ValueError(f"C++ archive missing {members.keys() - seen}")


def file_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def media(name):
    if name == "SHA256SUMS":
        return "text/plain"
    if name.endswith(".crate"):
        return VENDOR + "rust.crate.v1+gzip"
    if name.endswith(".whl"):
        return VENDOR + "python.wheel.v1+zip"
    if name == SWIFT:
        return VENDOR + "swift.xcframework.v1+zip"
    if name.startswith("novelai-image-sdk-go-"):
        return VENDOR + "go.module.v1.tar+gzip"
    if name.endswith(".tar.gz"):
        return VENDOR + "cpp.sdk.v1.tar+gzip"
    return VENDOR + "c.native.v1"


def stage(version, artifacts, source, repository, layout, crate_checksum):
    validate(version, repository, crate_checksum)
    revision = source_revision(source, version)
    if layout.exists():
        raise ValueError("layout destination already exists; start with a new directory")
    files = inventory(artifacts, version)
    with tempfile.TemporaryDirectory(dir=layout.parent) as tmp:
        work = Path(tmp)
        tree = work / "image"
        blobs = tree / "blobs/sha256"
        blobs.mkdir(parents=True)

        def descriptor(data, media_type):
            h = digest(data)
            (blobs / h).write_bytes(data)
            return {"mediaType": media_type, "size": len(data), "digest": "sha256:" + h}

        # Snapshot inputs before checking them. Verification and upload see exactly the same bytes.
        snapshots, layers = {}, {}
        def add(name, path):
            copy = work / name
            if copy != path:
                shutil.copyfile(path, copy)
            sha = file_hash(copy)
            blob = blobs / sha
            if not blob.exists():
                copy.replace(blob)
            snapshots[name] = blob
            layers[name] = {"mediaType": media(name), "size": blob.stat().st_size, "digest": "sha256:" + sha,
                            "annotations": {ANNOTATION + "title": name}}
        for name, path in files.items():
            add(name, path)
        pins = {p: snapshots[native_name(p)].name for p in NATIVE}
        verify_payloads(snapshots, pins, source, revision, version, crate_checksum)
        go_name = f"novelai-image-sdk-go-{version}.tar.gz"
        go_archive(work / go_name, source, revision, pins)
        add(go_name, work / go_name)
        sums = "".join(f"{layers[n]['digest'][7:]}  {n}\n" for n in sorted(layers))
        (work / "SHA256SUMS").write_bytes(sums.encode("ascii"))
        add("SHA256SUMS", work / "SHA256SUMS")
        annotations = {ANNOTATION + "source": "https://github.com/" + repository.lower(),
                       ANNOTATION + "revision": revision, ANNOTATION + "version": version,
                       ANNOTATION + "description": "NovelAI Image SDK release files; pull with ORAS"}
        manifest = {"schemaVersion": 2, "mediaType": IMAGE, "artifactType": VENDOR + "distribution.v1",
                    "config": descriptor(b"{}", EMPTY), "layers": [layers[k] for k in sorted(layers)],
                    "annotations": annotations}
        entry = descriptor(encoded(manifest), IMAGE)
        entry["annotations"] = {ANNOTATION + "ref.name": version}
        (tree / "index.json").write_bytes(encoded({"schemaVersion": 2, "mediaType": INDEX, "manifests": [entry]}))
        (tree / "oci-layout").write_bytes(encoded({"imageLayoutVersion": "1.0.0"}))
        tree.rename(layout)
        return entry["digest"]


def remote_digest(ref):
    result = subprocess.run(["oras", "resolve", ref], capture_output=True, text=True)
    if result.returncode:
        # ORAS normalizes missing manifests to ErrNotFound. Do not conflate transport/auth
        # errors or a missing executable with an absent tag; never proceed on ambiguity.
        msg = result.stderr.strip()
        if (re.search(r"\b(?:MANIFEST_UNKNOWN|NAME_UNKNOWN|manifest unknown|name unknown)\b", msg, re.I) or
                msg in {f"Error: {ref}: not found", f"Error response from registry: {ref}: not found",
                        f"Error response from registry: failed to resolve digest: {ref}: not found"}):
            return None
        raise RuntimeError(f"cannot determine registry state: {msg}")
    value = result.stdout.strip()
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("invalid digest from ORAS")
    return value


def publish(layout, version, repository, expected):
    ref = f"ghcr.io/{repository.lower()}-dist:{version}"
    current = remote_digest(ref)
    if current == expected:
        print(f"Already published and verified: {ref}@{expected}")
        return
    if current is not None:
        raise ValueError(f"{ref} exists with another digest; refusing to replace it")
    # GHCR has no conditional tag create. The calling workflow must serialize this version
    # and be the only package writer; there is deliberately no fallback --force or latest.
    subprocess.run(["oras", "cp", "--from-oci-layout", f"./{layout.name}@{expected}", ref],
                   cwd=layout.parent, check=True)
    if remote_digest(ref) != expected:
        raise ValueError(f"post-publish digest mismatch for {ref}")
    print(f"Verified {ref}@{expected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["stage", "publish"])
    parser.add_argument("version")
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--layout", required=True, type=Path)
    parser.add_argument("--crate-sha256", required=True)
    args = parser.parse_args()
    layout = args.layout.absolute()
    expected = stage(args.version, args.artifacts, args.source, args.repository, layout, args.crate_sha256)
    print(f"Validated local OCI layout: {layout} ({expected})")
    if args.mode == "publish":
        publish(layout, args.version, args.repository, expected)


if __name__ == "__main__":
    main()
