# NovelAI Image SDK

![NovelAI Image SDK：发光的镜头框住三幅风景](assets/readme-hero.jpg){ .hero }

用于 NovelAI 图像生成的非官方 Rust SDK，提供七种语言生态的绑定。本 SDK
最初是 [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP)
的图像后端。独立出 Rust 核心后，各语言绑定共用一套请求校验、Anlas
用量估算和错误映射。0.3 系列通过共用的 C ABI 加入了 Go、.NET 和 C++ 支持。

!!! note "非官方项目"
    这不是 NovelAI 官方产品。生成图像使用你自己的 NovelAI 账户，使用前请先读
    [NovelAI 服务的负责任使用要求](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/USAGE.md)。

## 快速开始

安装 Python wheel 并确认原生库能加载。此示例在本地列出可用模型，无需令牌，
也不会发送 API 请求。

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

Rust 用户运行 `cargo add novelai-image-sdk` 安装，API 见
[Rust API 文档](https://docs.rs/novelai-image-sdk)。各语言的安装命令与示例在
[语言绑定](bindings.md)页。

## 支持

| 语言 | 分发渠道 | 已发布的平台 |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | 从源码构建；Rust 1.100+ |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | Swift 包（本地 checkout） | macOS 12+（x64/ARM64）；不提供 iOS 二进制包 |
| Go | [Go 模块](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

如需从 GitHub Packages 安装镜像版本，请参阅
[安装指南](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/docs/github-packages.md)，其中包含 npm、Maven、NuGet
和原生文件的下载方式。

## 许可证

[MIT](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/LICENSE)。上游署名和依赖许可证见 [NOTICE](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/NOTICE) 与
[第三方声明](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/THIRD_PARTY_NOTICES.md)，版本历史见
[更新日志](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/CHANGELOG.md)。
