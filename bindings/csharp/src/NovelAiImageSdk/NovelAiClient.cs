using System.Text.Json;

namespace NovelAiImageSdk;

/// <summary>A NovelAI client. It is safe for concurrent use.</summary>
public sealed class NovelAiClient : IDisposable
{
    private IntPtr _handle;

    private NovelAiClient(IntPtr handle) => _handle = handle;

    public static NovelAiClient Create(Credentials credentials, ClientOptions? options = null)
    {
        ArgumentNullException.ThrowIfNull(credentials);
        var payload = new Dictionary<string, object?> { ["credentials"] = credentials };
        if (options is not null)
        {
            payload["options"] = options;
        }
        return new NovelAiClient(Bridge.NewClient(JsonSerializer.Serialize(payload, Bridge.Json)));
    }

    private IntPtr Handle => _handle == IntPtr.Zero
        ? throw new ObjectDisposedException(nameof(NovelAiClient))
        : _handle;

    public void Dispose()
    {
        if (_handle != IntPtr.Zero)
        {
            Native.nai_client_free(_handle);
            _handle = IntPtr.Zero;
        }
    }

    /// <summary>Generate images (V3 ZIP or V4+/V5 MessagePack, auto-detected).</summary>
    public IReadOnlyList<Image> Generate(GenerationRequest request) =>
        Bridge.Call<List<Image>>(Handle, "generate", request) ?? [];

    /// <summary>Drain a V4+/V5 stream into a list.</summary>
    public IReadOnlyList<GenerationEvent> CollectGeneration(GenerationRequest request, uint? maxEvents = null)
    {
        var payload = new Dictionary<string, object?> { ["request"] = request };
        if (maxEvents is not null)
        {
            payload["max_events"] = maxEvents;
        }
        return Bridge.Call<List<GenerationEvent>>(Handle, "collect_generation", payload) ?? [];
    }

    /// <summary>Validate a request and return the wire payload.</summary>
    public ResolvedRequest ResolveRequest(GenerationRequest request) =>
        Bridge.Call<ResolvedRequest>(Handle, "resolve_request", request)
        ?? throw new NovelAiException("internal", "empty resolved request", null, null, null);

    /// <summary>Price a request without sending it.</summary>
    public uint EstimateAnlasCost(GenerationRequest request, bool opus = false)
    {
        var value = Bridge.Call(Handle, "estimate_anlas_cost",
            new Dictionary<string, object?> { ["request"] = request, ["opus"] = opus });
        return value.GetProperty("anlas").GetUInt32();
    }

    /// <summary>Turn a reference image into a vibe token.</summary>
    public string EncodeVibe(string reference, double informationExtracted, string? model = null)
    {
        var payload = new Dictionary<string, object?>
        {
            ["reference"] = reference,
            ["information_extracted"] = informationExtracted,
        };
        if (model is not null)
        {
            payload["model"] = model;
        }
        return Bridge.Call<string>(Handle, "encode_vibe", payload) ?? "";
    }

    /// <summary>Upscale an image (V5 only, 4x).</summary>
    public Image Upscale(string imageBase64, uint factor = 4, string? model = null)
    {
        var payload = new Dictionary<string, object?>
        {
            ["image_base64"] = imageBase64,
            ["factor"] = factor,
        };
        if (model is not null)
        {
            payload["model"] = model;
        }
        return Bridge.Call<Image>(Handle, "upscale", payload) ?? new Image();
    }

    /// <summary>Run a ControlNet annotator.</summary>
    public Image Annotate(string imageBase64, string model) =>
        Bridge.Call<Image>(Handle, "annotate",
            new Dictionary<string, object?> { ["image_base64"] = imageBase64, ["model"] = model })
        ?? new Image();

    /// <summary>Run one Director tool.</summary>
    public Image Director(string tool, string imageBase64, string prompt = "", uint defry = 0,
        string? emotion = null, byte emotionLevel = 1)
    {
        var payload = new Dictionary<string, object?>
        {
            ["tool"] = tool,
            ["image_base64"] = imageBase64,
            ["prompt"] = prompt,
            ["defry"] = defry,
            ["emotion_level"] = emotionLevel,
        };
        if (emotion is not null)
        {
            payload["emotion"] = emotion;
        }
        return Bridge.Call<Image>(Handle, "director", payload) ?? new Image();
    }

    /// <summary>Ask the tagger for completing tags.</summary>
    public IReadOnlyList<TagSuggestion> SuggestTags(string prompt, string? model = null, string? language = null)
    {
        var payload = new Dictionary<string, object?> { ["prompt"] = prompt };
        if (model is not null)
        {
            payload["model"] = model;
        }
        if (language is not null)
        {
            payload["language"] = language;
        }
        return Bridge.Call<List<TagSuggestion>>(Handle, "suggest_tags", payload) ?? [];
    }

    /// <summary>The account subscription record.</summary>
    public JsonElement Subscription() => Bridge.Call(Handle, "get_subscription", null);

    /// <summary>The account user-data record.</summary>
    public JsonElement UserData() => Bridge.Call(Handle, "get_user_data", null);
}
