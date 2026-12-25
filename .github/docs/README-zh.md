<h1 align="center">NovelAI Image SDK</h1>

<p align="center">
  <img src="../../docs/assets/readme-hero.jpg" alt="NovelAI Image SDK：发光的镜头框住三幅风景" width="960" />
</p>

<p align="center">
  <a href="https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest"><img src="https://img.shields.io/github/v/release/xinvxueyuan/NovelAI-Image-SDK?label=release&amp;color=6157e8" alt="GitHub 最新版本" /></a>
  <a href="https://crates.io/crates/novelai-image-sdk"><img src="https://img.shields.io/crates/v/novelai-image-sdk?label=Rust&amp;color=be5a3c" alt="Rust crate 版本" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-16826e" alt="MIT 许可证" /></a>
</p>

<p align="center">用于 NovelAI 图像生成的非官方 Rust SDK，提供七种语言生态的绑定。</p>

<p align="center">
  <a href="README-zh.md">简体中文</a> ·
  <a href="README-ja.md">日本語</a> ·
  <a href="../../README.md">English</a> ·
  <a href="https://xinvxueyuan.github.io/NovelAI-Image-SDK/zh/">文档站</a>
</p>

## 项目发展

本 SDK 最初是 [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) 的图像后端。独立出 Rust 核心后，各语言绑定共用一套请求校验、Anlas 用量估算和错误映射。0.3 系列通过共用的 C ABI 加入了 Go、.NET 和 C++ 支持。版本历史见[更新日志](../../CHANGELOG.md)。

## 快速开始

安装 Python wheel 并确认原生库能加载。此示例在本地列出可用模型，无需令牌，也不会发送 API 请求。

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

如需使用自己的账户生成图像，请参见 [Python 示例](../../bindings/python/README.md)。Rust 用户可以运行 `cargo add novelai-image-sdk` 安装，并查阅 [Rust API 文档](https://docs.rs/novelai-image-sdk)。

## 支持

| 语言 | 分发渠道 | 已发布的平台 |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | 从源码构建；Rust 1.100+ |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | [Swift 包](../../bindings/swift/Package.swift) | macOS 12+（x64/ARM64）；不提供 iOS 二进制包 |
| Go | [Go 模块](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

如需从 GitHub Packages 安装镜像版本，请参阅[安装指南](../../docs/github-packages.md)，其中包含 npm、Maven、NuGet 和原生文件的下载方式。

## 感谢

感谢 [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) 的贡献者提供参考实现，也感谢为语言绑定和网络传输提供支持的 [UniFFI](https://github.com/mozilla/uniffi-rs)、[napi-rs](https://napi.rs/) 和 [wreq](https://github.com/0x676e67/wreq)。

## 许可证

[MIT](../../LICENSE)。上游署名和依赖许可证见 [NOTICE](../../NOTICE) 与[第三方声明](../../THIRD_PARTY_NOTICES.md)。

访问 NovelAI 时，请遵守 [NovelAI 服务的负责任使用要求](../../USAGE.md)。
