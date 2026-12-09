# Releasing

Push a version tag to release, or dispatch a formal run against that exact
existing tagged commit. Only a dry run may use an untagged feature branch. The `release.yml` workflow refuses a
tag whose version disagrees with `Cargo.toml`, whose commit is not on `main`, or
that lacks release notes, and it runs the full CI gate before publishing
anything.

## One-time setup

These are the credentials the workflow needs. Nothing is published until all of
them exist, so set them up before the first tag.

| Store | Secret / setting | Where it comes from |
|---|---|---|
| crates.io | `CARGO_REGISTRY_TOKEN` (repository secret) | <https://crates.io/settings/tokens>, scoped to `publish-new` + `publish-update` for this crate |
| PyPI | Trusted Publishing (no secret) | Add a trusted publisher on PyPI: owner `xinvxueyuan`, repository `NovelAI-Image-SDK`, workflow `release.yml`, environment `release` |
| npm | Trusted Publishing (no secret) | See [npm trusted publishing](#npm-trusted-publishing) below |
| Maven Central | `MAVEN_CENTRAL_USERNAME` / `MAVEN_CENTRAL_PASSWORD` | Central Portal token; the Gradle publish task reads these |
| NuGet | `NUGET_USER` (trusted publishing) or `NUGET_API_KEY` | See [NuGet](#nuget) below |
| GitHub | `GITHUB_TOKEN` | Automatic; the release job needs `contents: write` |

The `crate` job uses the `release` environment, so a required reviewer can gate
publication there.

### Maven Central needs a second call

Gradle's `maven-publish` only makes plain `PUT` requests to the OSSRH-compatible
endpoint, so the service has no way to tell when one deployment ends. It parks
each upload in an implicitly created staging repository that the Central
Publisher Portal never sees. After `gradle publish`, the workflow therefore
calls:

```text
POST https://ossrh-staging-api.central.sonatype.com/manual/upload/defaultRepository/<namespace>?publishing_type=automatic
```

with the same Portal token. `automatic` releases the deployment to Central once
it passes validation; `user_managed` (the default) would instead leave it in the
Portal queue for a manual click. The namespace must be the one owned by the
account that minted the token — `io.github.xinvxueyuan` here.

If a run fails between the upload and this call, the artifacts are stuck in an
open staging repository. `GET /manual/search/repositories?ip=any&state=open`
lists them and `DELETE /manual/drop/repository/<key>` cleans up; then re-run the
`maven` job.

Central verifies each `.asc` against a public keyserver, so the matching
**public** key must be published too. The workflow imports the signing secret,
exports the public half, and sends it to the three servers Central supports
(`keyserver.ubuntu.com`, `pgp.mit.edu`, `keys.openpgp.org`) before releasing.
`keys.openpgp.org` speaks VKS rather than HKP — it wants
`application/json` with a `keytext` field, not a form post.

Versions 0.1.0–0.1.9 were uploaded to staging but never released, so they never
reached Central. They are immutable releases in the SDK's own history; publish
a fresh patch rather than trying to backfill them.

### npm trusted publishing

The npm job holds **no token**. It authenticates with an OIDC ID token, which
GitHub mints for the job and which never leaves the run. Two consequences are
worth knowing before touching it:

- **The job must run Node 24.** Trusted publishing needs npm ≥ 11.5.1 and staged
  publishing needs ≥ 11.15.0; the Node 22 image ships npm 10.9.9, which silently
  falls back to token auth and then fails with `ENEEDAUTH`.
- **A version lands in the review queue, not on the registry.** CI runs
  `npm stage publish`, and a maintainer approves it with a one-time password at
  <https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk> → Staged
  Packages. That is the point: the account keeps 2FA enforced and CI holds no
  long-lived credential.
- **Approve staged packages in version order.** An approval publishes the
  version *and* moves the `latest` tag to it, so approving 0.2.1 after 0.2.2
  has shipped quietly points `npm i @xinvxueyuan/novelai-image-sdk` back at the
  older build. If that happens, move the tag back with a logged-in CLI:

  ```bash
  for p in '' -win32-x64-msvc -linux-x64-gnu -linux-arm64-gnu -darwin-arm64 -darwin-x64; do
    npm dist-tag add "@xinvxueyuan/novelai-image-sdk$p@X.Y.Z" latest
  done
  ```

  Trusted publishing cannot do this: `npm dist-tag` needs a granular token, so
  the workflow cannot repair it automatically.

### NuGet

The `csharp` job prefers NuGet trusted publishing: it exchanges the workflow's
OIDC token for a short-lived key with `NuGet/login`, which needs no stored
credential. Configure a policy at
<https://www.nuget.org/account/trustedpublishing> with:

| Field | Value |
|---|---|
| Policy owner | `xinvxueyuan` |
| Repository | `xinvxueyuan/NovelAI-Image-SDK` |
| Workflow file | `release.yml` |
| Environment | *(empty — the job does not declare one)* |

Then store the NuGet account name as the `NUGET_USER` secret. A long-lived
`NUGET_API_KEY` also works and is used when no policy is configured; without
either, the job still packs the package and attaches it to the GitHub release,
with a warning that NuGet was skipped.

Register a trusted publisher for **each of the six packages** (the root package
and the five platform packages), all pointing at the same place:

| Field | Value |
|---|---|
| Provider | GitHub Actions |
| Organization / user | `xinvxueyuan` |
| Repository | `NovelAI-Image-SDK` |
| Workflow filename | `release.yml` |
| Environment | `release` |

The environment must match the job: `npm-publish` declares `environment:
release`, and OIDC refuses a mismatch.

npm exposes this as `npm trust github` (interactive, 2FA, npm ≥ 11.15.0):

```bash
npm trust github @xinvxueyuan/novelai-image-sdk \
  --file release.yml --repo xinvxueyuan/NovelAI-Image-SDK \
  --env release --allow-stage-publish
```

Repeat for `@xinvxueyuan/novelai-image-sdk-{win32-x64-msvc,linux-x64-gnu,linux-arm64-gnu,darwin-arm64,darwin-x64}`.

**The first publish cannot use OIDC.** npm requires a package to already exist
before a trusted publisher can be configured for it, and refuses to create one
through trusted publishing ([npm/cli#8544][8544], still open). Bootstrap each
package once, locally, with an interactive 2FA login:

[8544]: https://github.com/npm/cli/issues/8544

```bash
# 1. Collect all five addons. The `npm` build job produces one per target, so a
#    dry run is enough — download `node-<target>` artifacts into bindings/node.
cd bindings/node
ls *.node                       # should list five: <binary>.<platformArchABI>.node

# 2. Log in once. This is the only step that prompts for a password or a
#    one-time code; everything after it is plain `npm publish` under that session.
npm login

# 3. Generate the platform manifests and file each addon into its directory.
npx napi create-npm-dirs
for addon in *.node; do
  suffix="${addon#*.}"; suffix="${suffix%.node}"
  mv "$addon" "npm/$suffix/"
done

# 4. Publish the platforms first: the root package's `optionalDependencies`
#    name them, and npm will not resolve a root package before they exist.
for dir in npm/*/; do npm publish "$dir" --access public; done
npm publish --access public
```

Deliberately **not** `napi pre-publish`: in napi-rs v3 that command runs
`npm publish` itself and creates a GitHub release, so it would bypass this
ordering and, on later releases, the staging review.

After that publish the trusted publishers can be registered (a newly created one
must complete its first successful publish within two days, or it expires and
has to be recreated), and every later release stages through CI with no
credential at all.

## Steps

1. **Pick the version.** `Cargo.toml`'s `[workspace.package].version` is the
   only hand-edited version.

2. **Update the changelog.** Rename `## [Unreleased]` to
   `## [X.Y.Z] - YYYY-MM-DD` and leave a fresh `## [Unreleased]` section.

3. **Write `release-notes/X.Y.Z.json`.** It is the GitHub release body; the
   `validate` job fails without it. See `release-notes/0.1.0.json` for the shape.

4. **Sync the manifests.**

   ```bash
   cargo xtask sync-versions          # writes the Python/npm/Kotlin/Swift manifests
   cargo xtask sync-versions --check  # what the release workflow verifies
   ```

5. **Regenerate the bindings** if the FFI surface changed:

   ```bash
   cargo xtask bindings
   ```

6. **Run the gate.**

   ```bash
   cargo xtask check
   ```

7. **Pre-compute the Swift checksum.** SwiftPM verifies the XCFramework
   archive against `bindings/swift/Package.swift`, and a tag is immutable, so
   the checksum has to be committed before the tag exists. Dispatch the
   workflow in dry-run mode (it publishes nothing) and read the
   `XCFramework checksum:` line from the `swift` job:

   ```bash
   gh workflow run release.yml -f version=X.Y.Z -f dry_run=true
   gh run watch
   ```

   Commit that checksum in `bindings/swift/Package.swift`. A preview reports
   the digest without publishing; a formal run stops before any registry
   write if the rebuilt bytes disagree with the pin.

8. **Commit and tag on `main`.**

   ```bash
   git commit -s -m "🏷️ chore(release): X.Y.Z"
   git push origin main
   git tag -s vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```

9. **Watch it.**

   ```bash
   gh run watch
   ```

## What gets published

| Artifact | Job | Destination |
|---|---|---|
| `novelai-image-sdk` crate | `crate` | crates.io |
| `novelai_image_sdk-*.whl` | `python-wheels` → `pypi` | PyPI (trusted publishing, OIDC) |
| `*.node` addons, six packages | `npm` → `npm-publish` | npm (trusted publishing, staged for review) |
| Kotlin JAR + natives | `kotlin` / `kotlin-native` → `maven` | Maven Central (uploads, then releases via the Portal) |
| `NovelAIImageSDK.xcframework.zip` | `swift` | GitHub release; the checksum goes into `bindings/swift/Package.swift` |
| `NovelAiImageSdk.<version>.nupkg` | `csharp` | NuGet (needs `NUGET_API_KEY`; otherwise attached to the release) |
| `novelai-image-sdk-cpp-<version>.tar.gz`, `novelai_image_sdk_c-*` | `c-package` | GitHub release |
| Go module | tag `bindings/go/vX.Y.Z` | proxy.golang.org (see below) |
| Release notes | `github-release` | GitHub release |

### The Go module tag comes after the release

The Go package downloads `novelai_image_sdk_c-<platform>` from the GitHub
release on first use and verifies it against `bindings/go/checksums.json`.
Those libraries are not bit-reproducible, so the checksums cannot be committed
before the tag exists. After `github-release` finishes:

```bash
gh release download "vX.Y.Z" --pattern 'novelai_image_sdk_c-*' -D /tmp/nai-c
cd /tmp/nai-c && sha256sum novelai_image_sdk_c-* > /tmp/nai-c/checksums
# map each asset to its platform tag in bindings/go/checksums.json
cd -
git commit -s -m "🔖 chore(go): pin the X.Y.Z native checksums"
git tag -s bindings/go/vX.Y.Z -m "bindings/go/vX.Y.Z"
git push origin main bindings/go/vX.Y.Z
```

The module tag does not have to point at the release commit; it only has to
contain the checksums for the assets that release published.

### Rerunning a release

The integrity gate checks the complete local asset set before registry
publication. If a Go module tag already exists, its five pinned native
checksums must match. The Swift archive must always match the tagged
manifest. For an existing GitHub Release, matching SHA-256 digests are
skipped; a different digest or an incomplete existing upload stops the run
without editing that asset. Only missing assets may be added. The final job
repeats the checks and verifies GitHub's reported SHA-256 for every upload.

Re-run failed jobs from the original workflow run when its artifacts remain
available, rather than rebuilding successful jobs. In particular the C
libraries need not rebuild byte-for-byte. If you can no longer supply the
original bytes, cut a new patch version. Never overwrite an asset or move a
tag to make a rerun pass. An independently damaged release requires explicit
maintainer investigation; this workflow does not repair it by replacement.

- **PyPI re-upload**: a version is immutable. Fix a bad release with a patch
  version, never by re-uploading the same one.
