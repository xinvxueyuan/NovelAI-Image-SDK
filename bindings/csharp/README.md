# NovelAiImageSdk for .NET

```bash
dotnet add package NovelAiImageSdk
```

```csharp
using NovelAiImageSdk;

using var client = NovelAiClient.Create(Credentials.FromToken("pst-..."));
foreach (var image in client.Generate(new GenerationRequest { Prompt = "1girl, cinematic lighting" }))
{
    Console.WriteLine($"{image.Filename} {image.DataBase64.Length}");
}
```

The package targets `net8.0` and carries the native library for `win-x64`,
`linux-x64`, `linux-arm64`, `osx-arm64` and `osx-x64` under
`runtimes/<rid>/native/`, so a plain `PackageReference` is enough.

Set `NOVELAI_SDK_LIBRARY` to point at a library built with
`cargo build -p novelai-image-ffi-c --release` instead of the packaged one.

Failures throw `NovelAiException`, which exposes `Kind`, `Code`, `Explanation`
and `Status`. Messages include NovelAI's ` [code X: explanation]` suffix.

Requests use `GenerationRequest`, the same 45-field shape as the other
bindings; omitted fields take the documented defaults, and `EstimateAnlasCost`
validates and prices a request without a network call.
