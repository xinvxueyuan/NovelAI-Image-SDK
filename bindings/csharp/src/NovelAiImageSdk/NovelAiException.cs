namespace NovelAiImageSdk;

/// <summary>A failure reported by the SDK.</summary>
public sealed class NovelAiException : Exception
{
    public NovelAiException(string kind, string reason, string? code, string? explanation, ushort? status)
        : base(reason)
    {
        Kind = kind;
        Code = code;
        Explanation = explanation;
        Status = status;
    }

    /// <summary>validation, authentication, missing-token, insufficient-credits, concurrency, provider, timeout, transport, response, image, config or internal.</summary>
    public string Kind { get; }

    /// <summary>NovelAI's error code when known.</summary>
    public string? Code { get; }

    /// <summary>NovelAI's documented explanation for <see cref="Code"/>.</summary>
    public string? Explanation { get; }

    /// <summary>The HTTP status when the failure came from a response.</summary>
    public ushort? Status { get; }
}
