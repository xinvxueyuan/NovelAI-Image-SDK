<h1 align="center">NovelAI Image SDK</h1>

<p align="center">
  <img src="docs/assets/readme-hero.jpg" alt="NovelAI Image SDK: a luminous lens framing three landscapes" width="960" />
</p>

<p align="center">
  <a href="https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest"><img src="https://img.shields.io/github/v/release/xinvxueyuan/NovelAI-Image-SDK?label=release&amp;color=6157e8" alt="Latest GitHub release" /></a>
  <a href="https://crates.io/crates/novelai-image-sdk"><img src="https://img.shields.io/crates/v/novelai-image-sdk?label=Rust&amp;color=be5a3c" alt="Rust crate version" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-16826e" alt="MIT license" /></a>
</p>

<p align="center">An unofficial Rust SDK for NovelAI image generation, with bindings for seven language ecosystems.</p>

<p align="center">
  <a href=".github/docs/README-zh.md">简体中文</a> ·
  <a href=".github/docs/README-ja.md">日本語</a> ·
  <a href="README.md">English</a> ·
  <a href="https://xinvxueyuan.github.io/NovelAI-Image-SDK/">Documentation</a>
</p>

## Development

The SDK began as the image backend for [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP). Extracting the Rust core let each binding share the same request validation, Anlas estimates and error mapping. The 0.3 series added Go, .NET and C++ through a shared C ABI. See the [changelog](CHANGELOG.md) for release history.

## Quick start

Install the Python wheel and check that its native library loads. This example lists available models locally: no token and no API request.

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

For image generation with your account, see the [Python example](bindings/python/README.md). For Rust, install with `cargo add novelai-image-sdk` and see the [Rust API docs](https://docs.rs/novelai-image-sdk).

## Support

| Language | Distribution | Published targets |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | Source build; Rust 1.100+ |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | [Swift package](bindings/swift/Package.swift) | macOS 12+ on x64/ARM64; no iOS binary |
| Go | [Go module](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

For a mirrored version, see [Installing from GitHub Packages](docs/github-packages.md) for npm, Maven, NuGet and downloadable native artifacts.

## Thanks

Thanks to the [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) contributors for the reference implementation, and to [UniFFI](https://github.com/mozilla/uniffi-rs), [napi-rs](https://napi.rs/) and [wreq](https://github.com/0x676e67/wreq) for the libraries behind the bindings and transport.

## License

[MIT](LICENSE). See [NOTICE](NOTICE) and [third-party notices](THIRD_PARTY_NOTICES.md) for upstream attribution and dependency licenses.

See [Responsible Use of NovelAI Services](USAGE.md) for requirements when accessing NovelAI.
