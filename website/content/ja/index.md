# NovelAI Image SDK

![NovelAI Image SDK：光るレンズに映る三つの風景](assets/readme-hero.jpg){ .hero }

NovelAI の画像生成向けの非公式 Rust SDK です。7 つの言語エコシステム向けに
バインディングを提供します。この SDK は
[NovelAI-Image-MCP](https://github.com/xinvxueyuan/NovelAI-Image-MCP) の
画像生成バックエンドとして始まりました。Rust コアを切り出したことで、各言語の
バインディングがリクエストの検証、Anlas の見積もり、エラーの変換を共通化
できました。0.3 系では、共通の C ABI を使って Go、.NET、C++ に対応しました。

!!! note "非公式プロジェクト"
    これは NovelAI の公式製品ではありません。生成にはご自身の NovelAI
    アカウントを使います。まず
    [NovelAI サービスの責任ある利用](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/USAGE.md)をお読みください。

## クイックスタート

Python の wheel をインストールし、ネイティブライブラリを読み込めることを
確認します。この例は利用可能なモデルをローカルで一覧表示します。トークンは
不要で、API リクエストも送信しません。

```sh
python -m pip install novelai-image-sdk
python -c "import novelai_image_sdk as sdk; print(sdk.version()); print(sdk.list_models())"
```

Rust では `cargo add novelai-image-sdk` でインストールし、
[Rust API ドキュメント](https://docs.rs/novelai-image-sdk)を参照して
ください。各言語のインストール方法とサンプルは
[言語バインディング](bindings.md)のページにあります。

## 対応環境

| 言語 | 配布先 | 配布対象 |
| --- | --- | --- |
| Rust | [crates.io](https://crates.io/crates/novelai-image-sdk) | ソースからビルド。Rust 1.100 以降 |
| Python | [PyPI](https://pypi.org/project/novelai-image-sdk/) | Linux x64 (glibc), macOS x64/ARM64, Windows x64 |
| TypeScript / Node.js | [npm](https://www.npmjs.com/package/@xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Kotlin / JVM | [Maven Central](https://central.sonatype.com/artifact/io.github.xinvxueyuan/novelai-image-sdk) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| Swift | Swift パッケージ（チェックアウト） | macOS 12 以降（x64/ARM64）。iOS バイナリは未提供 |
| Go | [Go モジュール](https://pkg.go.dev/github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C# / .NET | [NuGet](https://www.nuget.org/packages/NovelAiImageSdk) | .NET 8; Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |
| C / C++ | [GitHub Releases](https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/latest) | Linux x64/ARM64 (glibc), macOS x64/ARM64, Windows x64 |

ミラー版を利用する場合は、
[GitHub Packages からのインストール方法](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/docs/github-packages.md)を
参照してください。npm、Maven、NuGet の設定とネイティブファイルの取得方法を
説明しています。

## ライセンス

[MIT](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/LICENSE) ライセンスです。上流プロジェクトの著作権表示と依存関係の
ライセンスは、[NOTICE](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/NOTICE) と
[サードパーティに関する通知](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/THIRD_PARTY_NOTICES.md)をご覧ください。
リリース履歴は[変更履歴](https://github.com/xinvxueyuan/NovelAI-Image-SDK/blob/main/CHANGELOG.md)にあります。
