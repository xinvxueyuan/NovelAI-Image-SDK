namespace NovelAiImageSdk;

/// <summary>Stateless helpers.</summary>
public static class NovelAi
{
    /// <summary>The SDK version.</summary>
    public static string Version() => Bridge.Call<string>(IntPtr.Zero, "version", null) ?? "";

    /// <summary>The model catalog.</summary>
    public static IReadOnlyList<ModelInfo> ListModels() =>
        Bridge.Call<List<ModelInfo>>(IntPtr.Zero, "list_models", null) ?? [];

    /// <summary>NovelAI's explanation for a documented HTTP code.</summary>
    public static string? ErrorExplanation(ushort code) =>
        Bridge.Call<string>(IntPtr.Zero, "error_explanation",
            new Dictionary<string, object?> { ["code"] = code });

    /// <summary>Derive the 64-character login key from a password.</summary>
    public static string DeriveAccessKey(string username, string password) =>
        Bridge.Call<string>(IntPtr.Zero, "derive_access_key",
            new Dictionary<string, object?> { ["username"] = username, ["password"] = password }) ?? "";

    /// <summary>The Chrome header block every request carries.</summary>
    public static IReadOnlyDictionary<string, string> BrowserHeaders() =>
        Bridge.Call<Dictionary<string, string>>(IntPtr.Zero, "browser_headers", null)
        ?? new Dictionary<string, string>();
}
