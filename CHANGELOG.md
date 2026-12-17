# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.4] - 2026-12-17

### Added

- Mirror verified release artifacts to GitHub Packages: npm, Maven and NuGet registries plus GHCR OCI archives for the Rust crate, Python wheels, C/C++ and Swift archives, and Go native libraries.

### Fixed

- Bind the mirrored Rust crate to the exact release commit and distinguish missing OCI tags from registry errors in the GitHub Packages workflow.

### Changed

- Bump `napi`, `serde`, `tokio` and `rand` with their transitive dependencies, and refresh the SHA-pinned GitHub Actions.
- Simplify the README with a project hero image, synchronize the Chinese and Japanese READMEs, and document responsible use of NovelAI services.

## [0.3.3] - 2026-12-09

### Fixed

- Build the Linux x64 and arm64 native release libraries against glibc 2.28 and verify that baseline before publishing.
- Ship a matching CMake package version file so C++ consumers can request the exact published version.
- Include the golden fixtures in the Rust crate and test the unpacked crate as part of the shared release gate.
- Make the macOS C ABI library relocatable so external C++ consumers do not depend on the build machine's directory.

## [0.3.2] - 2026-12-09

### Fixed

- Restore async UniFFI calls and retain structured service error details. Regenerate and ship bindings with the matching native library.
- Redact credentials in supported diagnostic representations, enforce request and response limits, and prevent estimate-only or zero-event calls from starting image generation.
- Respect client model defaults, report conservative V5 pricing when credit is unknown, and reuse encoded Vibe references safely.
- Make native handle cleanup and output file creation safe, repair Go library discovery and Python wheel loading, and deploy the Windows C++ runtime next to the application.
- Verify the exact release source and immutable asset checksums before publishing. Expand installed-package, local HTTP, and release regression coverage.

## [0.3.1] - 2026-12-08

Repairs the C++ package 0.3.0 published.

### Fixed

- **The C++ tarball had no `CMakeLists.txt`.** It shipped the headers and the
  libraries but nothing to consume them, so `add_subdirectory` failed. The
  archive now carries the project file, which selects `lib/<platform>/` for
  the host and can be overridden with `NOVELAI_SDK_C_LIBRARY`.
- **`version()`, `error_explanation()` and `derive_access_key()` returned JSON
  literals.** They now return the value itself (the version string, the
  explanation, the 64-character key), and an undocumented code returns an
  empty string instead of `null`.

## [0.3.0] - 2026-12-08

Adds Go, .NET and C++ bindings on a shared C ABI.

### Added

- **A C ABI the three new bindings share.** `crates/novelai-image-ffi-c`
  exports `nai_client_new` / `nai_call` / `nai_buffer_free` /
  `nai_client_free` over the blocking client. Requests and results are JSON,
  so no per-language generated glue is needed. UniFFI's three generators pin
  three different contract versions (0.31 / 0.32 / 0.33), which is why these
  bindings do not use it.
- **Go module** `github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go`:
  `purego` (no cgo, cross-compiles like any Go package), typed requests and
  results, and an automatic download of the matching native library from the
  GitHub release, verified against a SHA-256 committed to the module.
  `NOVELAI_SDK_LIBRARY` points at a locally built library instead.
- **.NET package** `NovelAiImageSdk` (NuGet): P/Invoke over the same ABI,
  typed models, and `runtimes/<rid>/native/` entries for win-x64, linux-x64,
  linux-arm64, osx-arm64 and osx-x64.
- **C++ package**: header-only `novelai/image_sdk.hpp`, the shared libraries
  and a CMake interface target, attached to the GitHub release as
  `novelai-image-sdk-cpp-<version>.tar.gz`.
- The C# project version is now synced by `cargo xtask sync-versions`.

### Changed

- The C ABI, Go module, .NET package and C++ header are gated in the
  `Bindings` workflow and built for all five release platforms.

### Fixed

- **The Maven `sources` artifact carried all five native libraries.**
  `withSourcesJar()` follows the source sets, and `src/main/resources` is part
  of `main`, so the published `-sources.jar` re-packed 16.7 MB of `.dll` /
  `.so` / `.dylib` files. It now contains only the Kotlin sources.
- **A repair run of the Maven job failed on the duplicate upload.** Re-running
  the workflow is the documented repair path when the Portal hand-off dies, but
  Gradle rejected a version Central already held. The job now skips a version
  that is already released and polls `repo1` when an upload reports failure, so
  a late transfer continues to the hand-off instead of going red.

## [0.2.2] - 2026-12-08

Repairs the two wheel defects 0.2.1 published.

### Fixed

- **The macOS wheels were tagged with the runner's OS, not the deployment
  target.** `platform.mac_ver()` reports `26.0` on the `macos-26` runner, so
  0.2.1 shipped `macosx_26_0_arm64` / `macosx_26_0_x86_64` wheels: pip on
  macOS 12–25 could not install them, even though the dylibs declare `minos`
  11.0 (arm64) and 10.12 (x86_64). The tag is now `macosx_11_0_<arch>`, the
  minimum the Rust build targets.
- **The wheel carried a second, ABI-specific copy of the native library.** The
  cdylib is a ctypes target, but `bdist_wheel`'s internal rebuild dropped a
  `novelai_image_sdk_ffi.<abi>.so` / `.pyd` at the wheel root. It doubled the
  wheel size, shadowed the generated Python module, and contradicted the
  `py3-none` tag. Only the package-internal `.dylib` / `.dll` / `.so` ships
  now, and the publish job fails if a top-level native artifact reappears.

## [0.2.1] - 2026-12-08

Republishes every wrapper with the fixes that make the 0.2.0 artifacts usable.
The Rust API is unchanged.

### Fixed

- **`cargo deny check` failed on `main`.** `serde_json` 1.0.154 triggers
  RUSTSEC-2026-0649 (RawValue deserialized from a `Map` skips validation) and
  RUSTSEC-2026-0650 (a crafted `$serde_json::private::RawValue` overflows the
  stack). `cargo update -p serde_json` moves it to 1.0.157, which fixes both.
- **The published Kotlin JAR had no API.** `bindings/kotlin/generated/` is
  git-ignored and the Maven job never generated it, so the 0.2.0 artifact on
  Central contained only `NativeLoader.class`: `NovelAiClient`,
  `GenerationRequest` and every other type were missing. `compileKotlin` now
  fails when `generated/` is empty, the JAR job carries the generated sources
  to the Maven job, and a real `NativeSmokeTest` loads the bundle through
  `NativeLoader` on `gradle build`.
- **The Kotlin JAR could not load on Windows or x86_64 Linux.** `NativeLoader`
  looked for `libnovelai_image_sdk_ffi.dll`, but Windows libraries have no
  `lib` prefix, and the `kotlin-native` matrix omitted `linux-x64` and
  `mac-x64`. The loader accepts both spellings and the matrix builds every
  platform tag the loader asks for.
- **npm shipped without its TypeScript declarations.** `package.json` lists
  `index.d.ts` under `files`, but the `npm` job only uploaded `*.node`, so the
  published package had no `types` entry. The build now uploads
  `index.d.ts` and the publish job verifies `index.js` / `index.d.ts` before
  packing.
- **The macOS wheel claimed `universal2` but was `arm64`-only.** The
  `actions/setup-python` interpreter is universal2 while the Rust cdylib is
  built for the runner's own architecture, so an x86_64 Mac installed a wheel
  that crashed on import. The wheel is now tagged with the architecture that
  was actually built, and an Intel runner builds the `macosx_11_0_x86_64`
  wheel so x86_64 Macs install from PyPI at all.
- **The Swift package declared a checksum of zeros and an unused binary
  target.** SwiftPM refuses to fetch a binary target whose checksum does not
  match, and no target depended on the library, so every `uniffi_*` symbol was
  undefined. The checksum is now the real one, `NovelAIImageSDK` depends on
  `NovelAIImageSDKRust`, the iOS platform declaration is gone (the XCFramework
  is macOS-only), and the release repacks the archive deterministically and
  reports the checksum that must be committed to `Package.swift` before
  tagging.
- **The README advertised Go, C# and C++ bindings that do not exist.** Every
  tag lacks a `go.mod`, a `.csproj` and a `CMakeLists.txt`; `go get` fails on
  both the root module and `/bindings/go`, and NuGet has no
  `NovelAI.Image.Sdk`. The tables now say “not available” with the reason.
- **Maven Central never received a release.** The Gradle publication PUTs the
  artifacts to the OSSRH-compatible endpoint, which only stores them in an
  implicitly created staging repository: Gradle's `maven-publish` sends no
  signal marking where a deployment ends, so the service cannot hand it to the
  Central Publisher Portal on its own. Every version through 0.1.9 stayed
  invisible, and `io/github/xinvxueyuan/novelai-image-sdk` returned 404 on
  repo1. The release workflow now calls
  `POST /manual/upload/defaultRepository/<namespace>?publishing_type=automatic`
  after publishing, which transfers the deployment and releases it to Central
  once validation passes.
- **The Kotlin POM lacked `developers`.** Central requires developer
  information on every publication and would have rejected the staging
  contents. The POM now carries the maintainer's id, name and GitHub URL.
- **A rerun could not repair a sibling job.** `gh release create` fails when
  the release already exists, so re-running the workflow for a failed
  `maven` / `npm-publish` job went red at the last step. The job now uploads
  missing assets with `--clobber` when the release is present.

## [0.2.0] - 2026-11-25

Closes the FFI gap that kept the bindings from matching the Rust core.

### Added

- Every generation option the Rust core already supported now crosses both FFI
  boundaries: `dynamic_thresholding`, `smea`, `smea_dynamic`, `auto_smea`,
  `add_original_image`, `controlnet_strength`, `controlnet_condition`,
  `controlnet_model`, `reference_strengths`, `reference_information`,
  `character_prompts`, `use_coords`, `use_order`, `legacy_uc`,
  `normalize_reference_strengths`, `deliberate_euler_ancestral_bug`,
  `prefer_brownian`, `skip_cfg_above_sigma`, `legacy`, `legacy_v3_extend`,
  `inpaint_img2img_strength` and `straight_alpha`. Python, Kotlin, Swift,
  Node.js, Go, C#, and C++ callers were limited to a 24-field subset before.
- `NovelAiClient.collect_generation(request, max_events)` on the UniFFI
  bindings. UniFFI has no streaming export, so it drains the core's
  `stream_generation` stream into a list, matching Node's
  `collectGeneration`.

### Changed

- The UniFFI record now converts through `novelai_image_sdk::spec`, the same
  mapping the napi boundary uses, instead of a second hand-written 24-field
  conversion. A field added to the core spec is now available to both.

## [0.1.9] - 2026-11-25

Publishes the npm packages, and fixes the loader they shipped with.

### Fixed

- The npm entry point only searched its own directory for the native addon,
  which is where `napi build` puts it during local development. A published
  install never has it there — npm resolves the platform package and the addon
  lives in that directory — so `require('@xinvxueyuan/novelai-image-sdk')`
  threw "No native addon found" on every platform. It now resolves the host
  suffix, prefers a local build, falls back to the platform package, and fails
  with the list of published platforms.
- `npm` publishing goes through OIDC trusted publishing with `npm stage
  publish` instead of an access token: the version enters a review queue that a
  maintainer approves, so the account keeps 2FA and CI holds no credential. The
  job runs Node 24, because npm 10.9.9 (the Node 22 image) predates both
  trusted and staged publishing.

### Changed

- Kotlin plugin 2.1.0 → 2.4.21, JNA 5.15.0 → 5.19.1, and
  kotlinx-coroutines-core 1.10.2 → 1.11.0.
- `actions/setup-java` v4.7.1 → v6.3.0.

## [0.1.8] - 2026-11-25

### Fixed

- `cargo xtask sync-versions` matched a literal `{version}` template, so it
  never rewrote a manifest and always reported "up to date". PyPI received a
  0.1.0 wheel during the v0.1.7 release because of it. The template is now a
  regex with the version as a capture group, every match is replaced, and the
  npm platform dependencies are included.

## [0.1.7] - 2026-11-25

Publishes the PyPI wheel.

### Fixed

- The manylinux job left the unrepaird `linux_x86_64` wheel beside the
  repaired one, so the upload glob shipped both and PyPI rejected the batch.
  `auditwheel` now replaces `dist/`, and the dry run refuses to pass if a bare
  `linux_*` wheel is present.

## [0.1.6] - 2026-11-25

Publishes the PyPI wheel.

### Fixed

- The manylinux image has no interpreter on `PATH`; it ships them under
  `/opt/python`. The build step resolves the path itself, because
  `GITHUB_ENV` changes do not reach inside the container.

## [0.1.5] - 2026-11-25

Publishes the PyPI wheel.

### Fixed

- The manylinux container sets `HOME` differently from the container user's
  real home, which makes `rustup` refuse to install. `RUSTUP_HOME` and
  `CARGO_HOME` are now exported explicitly inside the container.

## [0.1.4] - 2026-11-25

Publishes the PyPI wheel.

### Fixed

- PyPI rejected the Linux wheel: the runner's glibc is too new to produce an
  installable manylinux tag. The Linux wheel now builds inside the official
  `manylinux_2_28` container and is repaired with `auditwheel`, so the tag
  reflects the symbols the binary actually needs.

## [0.1.3] - 2026-11-24

Publishes the npm packages.

### Fixed

- \`napi artifacts\` requires a separate \`artifacts/\` directory the release
  layout does not use; the addons are now routed into their platform packages
  by filename suffix, so a Windows binary cannot land in the macOS package.

## [0.1.2] - 2026-11-24

Completes the Windows and x86_64-macOS packaging.

### Fixed

- Multi-line build steps used POSIX syntax (`cp`, `for … done`, backslash
  continuations), which the Windows runner's PowerShell rejects. They are now
  single commands or a checked-in Python script.
- The npm jobs never ran `rustup target add`, so a non-host target failed with
  `can't find crate for core`.
- x86_64 macOS builds on the native Intel runner instead of cross-compiling
  BoringSSL.

## [0.1.1] - 2026-11-24

Completes the first release: the crate published as 0.1.0, and this patch
publishes the PyPI wheel, the npm addons and the macOS Swift framework.

### Fixed

- The Python wheel is retagged `py3-none-<platform>`; the extension is a
  ctypes-loaded cdylib, so it does not depend on the CPython ABI and now
  installs on every Python 3.
- The npm build on Windows forces `shell: bash`; a POSIX line continuation in
  the multi-line command fails under PowerShell.
- The Swift framework is macOS-only. BoringSSL is not cross-compiled for the
  iOS SDKs yet.

## [0.1.0] - 2026-11-24

First release: the Rust core and the Python, TypeScript, Kotlin and Swift
bindings, described in [`release-notes/0.1.0.json`](release-notes/0.1.0.json).

### Added

- `novelai-image-sdk` Rust core: request validation and normalization
  (`GenerationRequest` builder), V3 / V4+ / V5 wire payloads, ZIP and
  length-prefixed MessagePack parsing, Anlas cost estimation, the error
  taxonomy with NovelAI error codes/explanations, and the model capability
  tables.
- Chrome-fingerprinted HTTP client (`wreq` + BoringSSL) for every endpoint:
  generation, streaming, Director tools, upscale, annotate, vibe encoding, tag
  suggestions and account reads. Login with username/password (Argon2id key
  derivation) is cached at most once and retryable after failure.
- `blocking` feature with a synchronous facade for Go and C++ bindings.
- Golden-fixture parity tests generated from the reference Python
  implementation: byte-identical payloads across 21 model/action/preset cases,
  identical constants, Argon2 access keys, identical Anlas estimates and
  identical error messages.
- Live transport spike (`cargo xtask live-spike`) confirming the Chrome
  emulation reaches NovelAI's origin through Cloudflare.
- Bindings: Python (`novelai-image-sdk` on PyPI), TypeScript/Node
  (`@xinvxueyuan/novelai-image-sdk`), Kotlin/JVM
  (`io.github.xinvxueyuan:novelai-image-sdk`) and Swift (`NovelAIImageSDK`).
- Repository gate: `cargo xtask check` runs fmt, clippy, nextest, cargo-deny,
  REUSE, typos, tombi, the file-length cap and prek hooks, and CI runs the same
  set on the newest Linux, Windows and macOS runners.

### Known limitations

- Streaming is buffered in the bindings; only the Rust core exposes the
  incremental `Stream`.
- Go, C# and C++ bindings are planned for v0.2.
- The browser/WASM target is out of scope: the transport depends on controlling
  the TLS ClientHello.

## [0.0.0] - 2026-11-23

- Repository bootstrap.
