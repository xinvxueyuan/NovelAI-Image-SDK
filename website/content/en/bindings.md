# Language bindings

Every binding shares the Rust core's request validation, Anlas estimates
and error mapping. Generation needs a NovelAI token in `NOVELAI_TOKEN`;
validation and estimates run locally.

## Rust

```sh
cargo add novelai-image-sdk
```

API reference: [docs.rs/novelai-image-sdk](https://docs.rs/novelai-image-sdk).
Source build, Rust 1.100+.

## Python

```sh
python -m pip install novelai-image-sdk
```

Full example with account generation:
[bindings/python/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/python/README.md).

## TypeScript / Node.js

```sh
npm install @xinvxueyuan/novelai-image-sdk
```

Requires Node.js >= 20.17; `index.d.ts` is generated with the addon.
Example: [bindings/node/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/node/README.md).

## Kotlin / JVM

Maven Central: `io.github.xinvxueyuan:novelai-image-sdk`. Generation and the
other account calls are `suspend` functions. Example:
[bindings/kotlin/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/kotlin/README.md).

## Swift

macOS 12+ only; there is no iOS binary. SwiftPM installs git packages from the
repository root, so use a path dependency from a checkout after generating the
bindings (`cargo xtask bindings --language swift`). Details:
[bindings/swift/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/swift/README.md).

## Go

```sh
go get github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go@latest
```

No cgo: the native library is downloaded from the matching GitHub release on
first use and checked against the committed SHA-256. API docs:
[pkg.go.dev](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go).
Example: [bindings/go/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/go/README.md).

## C# / .NET

```sh
dotnet add package NovelAiImageSdk
```

Targets net8.0 and bundles the native library per RID. Example:
[bindings/csharp/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/csharp/README.md).

## C / C++

Download `novelai-image-sdk-cpp-<version>.tar.gz` from the
[latest release](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest),
unpack it beside your sources and `add_subdirectory` it; the wrapper is
header-only over the C ABI. Example:
[bindings/cpp/README.md](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/bindings/cpp/README.md).
