# NovelAI Image SDK

![NovelAI Image SDK: a luminous lens framing three landscapes](assets/readme-hero.jpg){ .hero }

An unofficial Rust SDK for NovelAI image generation, with bindings for seven
language ecosystems. The SDK began as the image backend for
[NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP).
Extracting the Rust core let each binding share the same request validation,
Anlas estimates and error mapping. The 0.3 series added Go, .NET and C++
through a shared C ABI.

!!! note "Unofficial"
    This is not an official NovelAI product. Generation uses your own NovelAI
    account; read [Responsible Use of NovelAI Services](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/USAGE.md) first.

## Quick start

Install the Python wheel and check that its native library loads. This example
lists available models locally: no token and no API request.

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

For Rust, install with `cargo add novelai-image-sdk` and see the
[Rust API docs](https://docs.rs/novelai-image-sdk). Per-language install
commands and examples are on the [bindings page](bindings.md).

## Support

| Language | Distribution | Published targets |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | Source build; Rust 1.100+ |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | Swift package (checkout) | macOS 12+ on x64/ARM64; no iOS binary |
| Go | [Go module](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

For a mirrored version, see
[Installing from GitHub Packages](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/docs/github-packages.md) for npm,
Maven, NuGet and downloadable native artifacts.

## License

[MIT](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/LICENSE). See [NOTICE](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/NOTICE) and
[third-party notices](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/THIRD_PARTY_NOTICES.md) for upstream attribution
and dependency licenses. Release history is in the
[changelog](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/CHANGELOG.md).
