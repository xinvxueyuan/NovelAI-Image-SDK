# Installing from GitHub Packages

Use GitHub Packages if your project already reads dependencies from GitHub. Node.js, Kotlin/JVM and .NET use their usual package managers. For Rust, Python, C, C++, Swift and Go, GitHub Container Registry (GHCR) distributes files, not a new language registry.

Choose a version listed for the package in [GitHub Packages](https://github.com/xinvxueyuan?tab=packages). Set `VERSION` to its number **without** the leading `v`. A [GitHub Release](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases) alone does not guarantee a mirror for that version. The [usual installation channels](../README.md#support) remain available independently.

## Read access

GitHub's npm, Maven and NuGet registries require authentication **even for public packages**. For a local install, provide your GitHub username as `GITHUB_USER` and a personal access token **(classic)** with `read:packages` as `GITHUB_PACKAGES_TOKEN`. The account needs read access to the package. In Actions, a job with `packages: read` can use its `GITHUB_TOKEN` if the workflow repository has package access. These credentials are for GitHub, not NovelAI.

Set those environment variables with your secret manager or CI. The configuration below references the variables; don't paste a token into a config file, URL or command history. Only GHCR allows anonymous pulls of public packages. See [GitHub Packages permissions](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages).

## Node.js: GitHub npm registry

Add these lines to the consuming project's `.npmrc`. Only the `@xinvxueyuan` scope changes registry; the credential is sent to the GitHub npm host only.

```ini
@xinvxueyuan:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=${GITHUB_PACKAGES_TOKEN}
```

```sh
npm install --save-exact "@xinvxueyuan/novelai-image-sdk@$VERSION"
node -e "console.log(require('@xinvxueyuan/novelai-image-sdk').version())"
```

Install the main package and keep optional dependencies enabled. npm selects the matching native package at the same version:

| Platform | Native package |
| --- | --- |
| Windows x64 | `@xinvxueyuan/novelai-image-sdk-win32-x64-msvc` |
| Linux x64 (glibc) | `@xinvxueyuan/novelai-image-sdk-linux-x64-gnu` |
| Linux ARM64 (glibc) | `@xinvxueyuan/novelai-image-sdk-linux-arm64-gnu` |
| macOS ARM64 | `@xinvxueyuan/novelai-image-sdk-darwin-arm64` |
| macOS x64 | `@xinvxueyuan/novelai-image-sdk-darwin-x64` |

For the regular [npm registry](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk), use the same package name without the GitHub scope mapping.

## Kotlin/JVM: GitHub Maven registry

Add this inside `dependencyResolutionManagement.repositories` in the consuming project's `settings.gradle.kts`. Only this module comes from GitHub; its dependencies can still resolve from Maven Central.

```kotlin
mavenCentral()
exclusiveContent {
    forRepository {
        maven {
            url = uri("https://maven.pkg.github.com/xinvxueyuan/NovelAI-Image-SDK")
            credentials {
                username = System.getenv("GITHUB_USER")
                password = System.getenv("GITHUB_PACKAGES_TOKEN")
            }
        }
    }
    filter { includeModule("io.github.xinvxueyuan", "novelai-image-sdk") }
}
```

Then declare the dependency in the module's `build.gradle.kts`:

```kotlin
val sdkVersion = providers.environmentVariable("VERSION").get()
dependencies { implementation("io.github.xinvxueyuan:novelai-image-sdk:$sdkVersion") }
```

To use [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) instead, keep the coordinate and remove the GitHub repository block.

## .NET: GitHub NuGet registry

Add a named source and mapping to your project's `NuGet.Config` (merge with any existing sources and mappings). The exact package ID takes precedence over the wildcard, which leaves other packages on nuget.org.

```xml
<configuration>
  <packageSources>
    <add key="GitHubNovelAI" value="https://nuget.pkg.github.com/xinvxueyuan/index.json" />
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="GitHubNovelAI"><package pattern="NovelAiImageSdk" /></packageSource>
    <packageSource key="nuget.org"><package pattern="*" /></packageSource>
  </packageSourceMapping>
</configuration>
```

In a POSIX shell, supply credentials for that **named source only** and run from the .NET project directory:

```sh
export NuGetPackageSourceCredentials_GitHubNovelAI="Username=$GITHUB_USER;Password=$GITHUB_PACKAGES_TOKEN;ValidAuthenticationTypes=Basic"
dotnet add package NovelAiImageSdk --version "$VERSION"
```

To use [nuget.org](https://www.nuget.org/packages/NovelAiImageSdk) instead, no GitHub source, mapping or credential is needed.

## Rust, Python, C/C++, Swift and Go: GHCR files

With [ORAS 1.x](https://oras.land/docs/commands/oras_pull/), pull the versioned bundle into an empty directory. It is an OCI artifact, **not** a container to run. Use the public command only after the maintainer has made the [GHCR package public](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry); new GHCR packages are private by default.

```sh
ref="ghcr.io/xinvxueyuan/novelai-image-sdk-dist:$VERSION"
# Public package:
oras pull -o dist "$ref"
# OR, if private and your account has read access:
printf '%s' "$GITHUB_PACKAGES_TOKEN" | oras pull -u "$GITHUB_USER" --password-stdin -o dist "$ref"
```

To pin the exact bundle, replace `:$VERSION` with `@sha256:<trusted manifest digest>`. Check the downloaded files before unpacking them (GNU/Linux or Git Bash):

```sh
(cd dist && sha256sum -c SHA256SUMS)
```

The checksum list detects damaged or missing files; it does not authenticate a tag. The examples below assume the pull directory is `./dist`.

### Rust and Python

For Rust, extract the source crate and add a local dependency from your consuming project. Cargo still needs the normal build dependencies. To use [crates.io](https://crates.io/crates/novelai-image-sdk) instead, run `cargo add novelai-image-sdk`.

```sh
tar -xzf "dist/novelai-image-sdk-$VERSION.crate" -C dist
cargo add --path "./dist/novelai-image-sdk-$VERSION"
```

For Python, let pip choose the compatible wheel in your virtual environment (Linux glibc x64, macOS x64/ARM64 or Windows x64). The version check needs no API token. [PyPI](https://pypi.org/project/novelai-image-sdk/) remains the normal index.

```sh
python -m pip install --no-index --find-links=dist "novelai-image-sdk==$VERSION"
python -c "import novelai_image_sdk as s; print(s.version())"
```

### C and C++

For C, load the shared library for your platform:

| Platform | File in `dist/` |
| --- | --- |
| Linux x64 / ARM64 | `novelai_image_sdk_c-linux-x64.so` / `novelai_image_sdk_c-linux-arm64.so` |
| macOS x64 / ARM64 | `novelai_image_sdk_c-mac-x64.dylib` / `novelai_image_sdk_c-mac-arm64.dylib` |
| Windows x64 | `novelai_image_sdk_c-win-x64.dll`; link MSVC consumers with `novelai_image_sdk_c-win-x64.lib` and deploy the DLL as `novelai_image_sdk_c.dll` beside the executable. |

The [C ABI declarations](../bindings/cpp/include/novelai/image_sdk.hpp) list the exported functions. For C++, extract `novelai-image-sdk-cpp-$VERSION.tar.gz` into its own directory. It contains the headers, CMake files and correctly named native libraries. Follow the [CMake consumer instructions](../bindings/cpp/README.md), just as for the GitHub Release archive.

### Swift

`NovelAIImageSDK.xcframework.zip` is the macOS x64/ARM64 binary, not an iOS framework or a Swift registry package. For SwiftPM, check out the matching GitHub release tag, generate the Swift wrapper, and use the local `bindings/swift` package. Its manifest pins the GitHub Release ZIP. See [Swift installation](../bindings/swift/README.md#installation).

For a manual install, compare `swift package compute-checksum dist/NovelAIImageSDK.xcframework.zip` with the checksum in that tag's manifest. Extract the XCFramework and use a local binary target alongside the matching generated Swift source.

### Go

The normal install remains `go get "github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go@v$VERSION"`. It requires the separate `bindings/go/v<VERSION>` tag. The [Go loader](../bindings/go/README.md#the-native-library) uses checksums for the corresponding release library.

To consume the OCI files instead, run the following from your Go project (Linux x64 example). The archive extracts into `dist/go/`. The local replacement keeps the original module import path; the absolute library override avoids the loader's separate GitHub download. Go may still need to fetch ordinary module dependencies.

```sh
tar -xzf "dist/novelai-image-sdk-go-$VERSION.tar.gz" -C dist
module=github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go
go mod edit "-require=$module@v$VERSION" "-replace=$module=./dist/go"
export NOVELAI_SDK_LIBRARY="$PWD/dist/novelai_image_sdk_c-linux-x64.so"
```

## Maintaining the mirror

The [GitHub Packages workflow](../.github/workflows/github-packages.yml) runs after a successful version-tag push in the main Release workflow. It only mirrors already-verified artifacts. It does not build a new version or modify the original release. Maven mirrors the runtime JAR and POM; use Maven Central for sources and Javadoc artifacts.

To backfill a version whose Release workflow still retains the required artifacts, including the sealed npm tarballs, start with a read-only rehearsal. Older releases without sealed tarballs cannot be backfilled by this workflow. Use the run ID from the **successful tag-push run**, not from an earlier preview.

```sh
gh workflow run github-packages.yml --ref main \
  -f version="$VERSION" -f release-run-id="$RELEASE_RUN_ID" -f dry_run=true
```

Use `dry_run=false` with the same inputs only after rehearsal succeeds. The publishing jobs use the repository's Actions token. Existing, byte-identical packages are accepted; a byte conflict halts that channel without replacing the release. Check the visibility of newly created packages in GitHub Package settings before announcing access.
