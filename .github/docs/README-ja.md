<h1 align="center">NovelAI Image SDK</h1>

<p align="center">
  <img src="../../docs/assets/readme-hero.jpg" alt="NovelAI Image SDK：光るレンズに映る三つの風景" width="960" />
</p>

<p align="center">
  <a href="https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest"><img src="https://img.shields.io/github/v/release/xinvxueyuan/NovelAI-Image-SDK?label=release&amp;color=6157e8" alt="GitHub の最新リリース" /></a>
  <a href="https://crates.io/crates/novelai-image-sdk"><img src="https://img.shields.io/crates/v/novelai-image-sdk?label=Rust&amp;color=be5a3c" alt="Rust クレートのバージョン" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-16826e" alt="MIT ライセンス" /></a>
</p>

<p align="center">NovelAI の画像生成向けの非公式 Rust SDK です。7 つの言語エコシステム向けにバインディングを提供します。</p>

<p align="center">
  <a href="README-zh.md">简体中文</a> ·
  <a href="README-ja.md">日本語</a> ·
  <a href="../../README.md">English</a> ·
  <a href="https://xinvxueyuan.github.io/NovelAI-Image-SDK/ja/">ドキュメント</a>
</p>

## 開発の経緯

この SDK は、[NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) の画像生成バックエンドとして始まりました。Rust コアを切り出したことで、各言語のバインディングがリクエストの検証、Anlas の見積もり、エラーの変換を共通化できました。0.3 系では、共通の C ABI を使って Go、.NET、C++ に対応しました。リリース履歴は[変更履歴](../../CHANGELOG.md)をご覧ください。

## クイックスタート

Python の wheel をインストールし、ネイティブライブラリを読み込めることを確認します。この例は利用可能なモデルをローカルで一覧表示します。トークンは不要で、API リクエストも送信しません。

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

ご自身のアカウントで画像を生成するには、[Python のサンプル](../../bindings/python/README.md)をご覧ください。Rust では `cargo add novelai-image-sdk` でインストールし、[Rust API ドキュメント](https://docs.rs/novelai-image-sdk)を参照してください。

## 対応環境

| 言語 | 配布先 | 配布対象 |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | ソースからビルド。Rust 1.100 以降 |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | [Swift パッケージ](../../bindings/swift/Package.swift) | macOS 12 以降（x64/ARM64）。iOS バイナリは未提供 |
| Go | [Go モジュール](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

ミラー版を利用する場合は、[GitHub Packages からのインストール方法](../../docs/github-packages.md)を参照してください。npm、Maven、NuGet の設定とネイティブファイルの取得方法を説明しています。

## 謝辞

参照実装を提供してくださった [NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) のコントリビューター、およびバインディングや通信を支える [UniFFI](https://github.com/mozilla/uniffi-rs)、[napi-rs](https://napi.rs/)、[wreq](https://github.com/0x676e67/wreq) の開発者に感謝します。

## ライセンス

[MIT](../../LICENSE) ライセンスです。上流プロジェクトの著作権表示と依存関係のライセンスは、[NOTICE](../../NOTICE) と[サードパーティに関する通知](../../THIRD_PARTY_NOTICES.md)をご覧ください。

NovelAI にアクセスする際は、[NovelAI サービスの責任ある利用](../../USAGE.md)に記載されている要件を守ってください。
