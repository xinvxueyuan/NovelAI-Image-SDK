#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
# Usage: bash scripts/github_packages_native.sh npm|maven|nuget DIR VERSION [--check]
# --check runs the same sealed-input checks as publish, entirely offline.
set -eu
exec python3 -I - "$@" <<'PY'
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tarfile
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET
from zipfile import ZipFile

REPO = "xinvxueyuan/NovelAI-Image-SDK"
SCOPE = "@xinvxueyuan/novelai-image-sdk"
TAGS = ("win32-x64-msvc", "linux-x64-gnu", "linux-arm64-gnu", "darwin-arm64", "darwin-x64", "")
GAV = ("io.github.xinvxueyuan", "novelai-image-sdk")
NUGET = "NovelAiImageSdk"
NPM_HOST = "npm.pkg.github.com"
MAVEN_HOST = "maven.pkg.github.com"
NUGET_HOST = "nuget.pkg.github.com"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def names(kind, version):
    if kind == "npm":
        return [f"xinvxueyuan-novelai-image-sdk{('-' + t) if t else ''}-{version}.tgz" for t in TAGS]
    if kind == "maven":
        return [f"{GAV[1]}-{version}.{ext}" for ext in ("jar", "pom")]
    return [f"{NUGET}.{version}.nupkg"]


def xml_identity(el, required):
    require(el is not None, "missing artifact metadata")
    for key, expected in required.items():
        found = el.findall("{*}" + key)
        require(len(found) == 1 and found[0].text == expected, f"incorrect {key}: expected {expected}")


def validate_inventory(kind, root, version):
    require(re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version),
            "expected the stable release's X.Y.Z version")
    files = names(kind, version)
    require(not root.is_symlink(), "symlinked artifact directory")
    present = list(root.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in present), "non-file in artifact directory")
    require({p.name for p in present} == set(files) | {"SHA256SUMS"}, "unexpected artifact inventory")
    sealed = {}
    for line in (root / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64}) [ *]([^/\\\s]+)", line)
        require(match and match[2] not in sealed, "invalid or duplicate SHA256SUMS entry")
        sealed[match[2]] = match[1].lower()
    require(set(sealed) == set(files), "checksum inventory differs from the expected filenames")
    for name in files:
        require(digest(root / name) == sealed[name], f"SHA-256 mismatch for {name}")
    if kind == "npm":
        for tag, filename in zip(TAGS, files):
            name = SCOPE + ("-" + tag if tag else "")
            with tarfile.open(root / filename, "r:gz") as tar:
                items = [m for m in tar if m.name == "package/package.json"]
                require(len(items) == 1 and items[0].isfile() and items[0].size < 1024 ** 2,
                        "missing or ambiguous npm manifest")
                meta = json.load(tar.extractfile(items[0]))
            require((meta["name"], meta["version"]) == (name, version), f"wrong npm identity: {name}")
            cfg = meta.get("publishConfig", {})
            require(isinstance(cfg, dict) and set(cfg) <= {"access", "provenance"}, "unsafe publishConfig")
            if not tag:
                require(meta.get("optionalDependencies") == {f"{SCOPE}-{t}": version for t in TAGS if t},
                        "root npm dependencies do not point to the five sealed packages")
    elif kind == "maven":
        pom = ET.parse(root / files[1]).getroot()
        xml_identity(pom, {"groupId": GAV[0], "artifactId": GAV[1], "version": version})
        require(pom.tag.rsplit("}", 1)[-1] == "project", "not a Maven POM")
        require(not any(e.tag.rsplit("}", 1)[-1] in {"parent", "build", "profiles", "repositories",
                        "distributionManagement", "pluginRepositories", "extensions"} for e in pom.iter()),
                "refusing a POM containing executable build or repository configuration")
        with ZipFile(root / files[0]) as jar:
            require("io/github/xinvxueyuan/novelai/image/sdk/NativeLoader.class" in jar.namelist(),
                    "not the Kotlin runtime JAR")
    else:
        with ZipFile(root / files[0]) as pkg:
            manifests = [n for n in pkg.namelist() if n.lower().endswith(".nuspec")]
            require(len(manifests) == 1 and pkg.getinfo(manifests[0]).file_size < 1024 ** 2,
                    "ambiguous or oversized NuGet manifest")
            meta = ET.fromstring(pkg.read(manifests[0])).find("{*}metadata")
            xml_identity(meta, {"id": NUGET, "version": version})
    return sealed


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def origin(url, host):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc == host and not parts.fragment


class Registry:
    def __init__(self, host, actor, token):
        self.host, self.token = host, token
        self.auth = ("Bearer " + token if host == NPM_HOST else
                     "Basic " + base64.b64encode(f"{actor}:{token}".encode()).decode())
        self.http = build_opener(NoRedirect())

    def fetch(self, url, *, content=False, optional=False, put=None):
        # Only the original GitHub registry ever gets auth. A signed blob
        # redirect is downloaded without credentials; mutations never redirect.
        require(origin(url, self.host), "off-registry initial URL")
        for _ in range(8):
            local = origin(url, self.host)
            headers = {"User-Agent": "NovelAI-Image-SDK GitHub Packages mirror"}
            if local:
                headers["Authorization"] = self.auth
            data = None
            if put:
                data, headers["Content-Type"] = put
                headers["X-NuGet-ApiKey"] = self.token
            req = Request(url, headers=headers, data=data, method="PUT" if put else "GET")
            try:
                with self.http.open(req, timeout=120) as resp:
                    if content:
                        return hashlib.file_digest(resp, "sha256").hexdigest()
                    if put:
                        return True
                    raw = resp.read(16 * 1024 ** 2 + 1)
                    require(len(raw) <= 16 * 1024 ** 2, "registry metadata too large")
                    return json.loads(raw)
            except HTTPError as exc:
                with exc:
                    if exc.code == 404 and optional and local:
                        return None
                    if not put and exc.code in {301, 302, 303, 307, 308} and exc.headers.get("Location"):
                        url = urljoin(url, exc.headers["Location"])
                        dst = urlsplit(url)
                        require(origin(url, self.host) or (dst.scheme == "https" and not dst.username
                                and not dst.password and dst.port in (None, 443) and dst.hostname and
                                dst.hostname.endswith((".githubusercontent.com", ".blob.core.windows.net"))),
                                "unexpected registry redirect")
                        continue
                    raise RuntimeError(f"{self.host}: HTTP {exc.code}") from None
        raise RuntimeError("too many registry redirects")


def npm_remote(reg, pkg, version):
    meta = reg.fetch(f"https://{NPM_HOST}/{quote(pkg, safe='@')}", optional=True)
    if meta is None:
        return None
    require(meta.get("name") == pkg and isinstance(meta.get("versions"), dict), "invalid npm metadata")
    if version not in meta["versions"]:
        return None
    released = meta["versions"][version]
    require((released["name"], released["version"]) == (pkg, version), "wrong npm version metadata")
    return reg.fetch(released["dist"]["tarball"], content=True)


def compare(remote, expected, name):
    if remote is None:
        return False
    require(remote == expected, f"{name} already exists with DIFFERENT bytes; refusing any overwrite")
    return True


def ensure_written(probe, write, expected, name):
    # A conflict may be a concurrent identical write; only observed identical
    # bytes make it a success. Do not delete, overwrite, or retry a mutation.
    error = None
    try:
        write()
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        error = type(exc).__name__
    for delay in (0, 2, 4, 8, 16):
        if delay:
            time.sleep(delay)
        if compare(probe(), expected, name):
            print(f"verified {name}")
            return
    raise RuntimeError(f"{name} not verifiable after attempted upload ({error or 'not visible'})")


def npm_publish(root, version, sealed, reg, tmp):
    npmrc = tmp / "github.npmrc"
    npmrc.write_text("@xinvxueyuan:registry=https://npm.pkg.github.com/\n"
                     "//npm.pkg.github.com/:_authToken=${GH_PACKAGES_TOKEN}\n", encoding="utf-8")
    tasks = []
    for tag, filename in zip(TAGS, names("npm", version)):
        name = SCOPE + ("-" + tag if tag else "")
        probe = lambda name=name: npm_remote(reg, name, version)
        if not compare(probe(), sealed[filename], name):
            tasks.append((filename, name, probe))
    for filename, name, probe in tasks:  # platforms first; root last
        if compare(probe(), sealed[filename], name):
            continue
        ensure_written(probe, lambda: subprocess.run(
            ["npm", "publish", str(root / filename), "--ignore-scripts", "--provenance=false",
             "--registry=https://npm.pkg.github.com", f"--userconfig={npmrc}"], cwd=tmp, check=True),
            sealed[filename], name)


def maven_publish(root, version, sealed, reg, tmp):
    jar, pom = names("maven", version)
    url = f"https://{MAVEN_HOST}/{REPO}"
    prefix = f"{url}/{GAV[0].replace('.', '/')}/{GAV[1]}/{version}/"

    def probe():
        checks = [compare(reg.fetch(prefix + f, content=True, optional=True), sealed[f], f) for f in (jar, pom)]
        return checks

    before = probe()
    if all(before):
        return
    require(not any(before), "partial Maven coordinate; refusing to redeploy an existing JAR/POM")
    # deploy-file attaches the unmodified local POM. Run outside the checkout;
    # no project build, lifecycle, credentials on argv, or Central upload.
    settings = tmp / "settings.xml"
    settings.write_text("<settings><servers><server><id>github-sdk</id>"
                        "<username>${env.GITHUB_ACTOR}</username><password>${env.GH_PACKAGES_TOKEN}</password>"
                        "</server></servers></settings>", encoding="utf-8")
    def write():
        subprocess.run(["mvn", "--batch-mode", "--no-transfer-progress", "--settings", str(settings),
                        "org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file", f"-Durl={url}",
                        "-DrepositoryId=github-sdk", f"-Dfile={root / jar}", f"-DpomFile={root / pom}",
                        "-DgeneratePom=false"], cwd=tmp, check=True)
    ensure_written(lambda: "verified" if all(probe()) else None, write, "verified", f"Maven {version}")


def nuget_publish(root, version, sealed, reg):
    filename, = names("nuget", version)
    base = f"https://{NUGET_HOST}/{REPO.split('/')[0]}"
    resources = reg.fetch(base + "/index.json")["resources"]

    def service(kind):
        urls = {row["@id"] for row in resources if row.get("@type") == kind}
        require(len(urls) == 1, f"missing/ambiguous NuGet {kind} service")
        url, = urls
        require(origin(url, NUGET_HOST) and urlsplit(url).path.split("/")[1].lower() == REPO.split("/")[0],
                "unexpected NuGet service origin or namespace")
        return url

    download = service("PackageBaseAddress/3.0.0").rstrip("/")
    upload = service("PackagePublish/2.0.0")
    id_ = NUGET.lower()
    probe = lambda: reg.fetch(f"{download}/{id_}/{version}/{id_}.{version}.nupkg", content=True, optional=True)
    if compare(probe(), sealed[filename], filename):
        return

    def write():
        # NuGet V3 PackagePublish/2.0.0: the first form item is the original
        # .nupkg. Do not re-pack it or pass the API key on the command line.
        boundary = secrets.token_hex(24)
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="package"; filename="{filename}"'
                '\r\nContent-Type: application/octet-stream\r\n\r\n').encode()
        body += (root / filename).read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        reg.fetch(upload, put=(body, "multipart/form-data; boundary=" + boundary))
    ensure_written(probe, write, sealed[filename], filename)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("npm", "maven", "nuget"))
    ap.add_argument("directory", type=Path)
    ap.add_argument("version")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    sealed = validate_inventory(args.mode, args.directory, args.version)
    if args.check:
        print(f"{args.mode}: verified local coordinates, inventory and SHA-256 ({len(sealed)} files)")
        return
    require(os.environ["GITHUB_REPOSITORY"].lower() == REPO.lower(), "wrong workflow repository")
    actor, token = os.environ["GITHUB_ACTOR"], os.environ["GH_PACKAGES_TOKEN"]
    require(actor and token, "missing registry credentials")
    root = args.directory.resolve()
    host = {"npm": NPM_HOST, "maven": MAVEN_HOST, "nuget": NUGET_HOST}[args.mode]
    reg = Registry(host, actor, token)
    if args.mode == "nuget":
        nuget_publish(root, args.version, sealed, reg)
    else:
        with tempfile.TemporaryDirectory(prefix="sdk-ghpkgs-") as directory:
            method = npm_publish if args.mode == "npm" else maven_publish
            method(root, args.version, sealed, reg, Path(directory))
    print(f"{args.mode}: all GitHub Packages bytes match the verified release inputs")


if __name__ == "__main__":
    main()
PY
