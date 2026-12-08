// swift-tools-version: 5.9
//
// Swift Package for novelai-image-sdk.
//
// UniFFI emits `NovelAIImageSDK.swift`, a C header and a module map. The native
// library is shipped as a binary target (an XCFramework built in CI), because a
// Swift package cannot compile Rust itself.

import PackageDescription

let package = Package(
    name: "NovelAIImageSDK",
    platforms: [
        .macOS(.v12),
    ],
    products: [
        .library(name: "NovelAIImageSDK", targets: ["NovelAIImageSDK"]),
    ],
    targets: [
        // The generated bindings. `generated/` is produced by
        // `cargo xtask bindings --language swift`. The XCFramework carries the
        // `NovelAIImageSDKFFI` clang module, so linking the binary target is
        // what resolves `uniffi_*`; the old `systemLibrary` wrapper declared
        // the headers but never linked a library.
        .target(
            name: "NovelAIImageSDK",
            dependencies: ["NovelAIImageSDKRust"],
            path: "generated",
            sources: ["NovelAIImageSDK.swift"]
        ),
        // The static library, built per-platform in CI and attached to the
        // GitHub release. `url` is kept in step with the workspace version by
        // `cargo xtask sync-versions`; `checksum` is the SHA-256 of
        // `NovelAIImageSDK.xcframework.zip` printed by the `swift` release job
        // (`swift package compute-checksum`) and must be refreshed here for
        // every tag — SwiftPM refuses to fetch the binary target otherwise.
        .binaryTarget(
            name: "NovelAIImageSDKRust",
            url: "https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/download/v0.2.1/NovelAIImageSDK.xcframework.zip",
            checksum: "612bca3df9a83d49b0153cf837b341accbb071a079e13480ea067d70bc01ed92"
        ),
    ]
)
