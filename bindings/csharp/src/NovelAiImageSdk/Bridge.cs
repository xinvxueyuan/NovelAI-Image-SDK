using System.Text;
using System.Text.Json;

namespace NovelAiImageSdk;

internal static class Bridge
{
    internal static readonly JsonSerializerOptions Json = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        DictionaryKeyPolicy = JsonNamingPolicy.SnakeCaseLower,
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
    };

    internal static JsonElement Call(ClientHandle? client, string method, object? payload)
    {
        var encoded = payload is null ? null : JsonSerializer.Serialize(payload, Json);
        var output = default(Native.Buffer);
        var status = client is null
            ? Native.nai_call_stateless(IntPtr.Zero, method, encoded, ref output)
            : Native.nai_call(client, method, encoded, ref output);
        if (status != 0)
        {
            throw new NovelAiException("internal", $"nai_call returned {status}", null, null, null);
        }
        var bytes = Read(ref output);
        using var document = JsonDocument.Parse(bytes);
        var root = document.RootElement;
        if (root.GetProperty("ok").GetBoolean())
        {
            return root.TryGetProperty("value", out var value) ? value.Clone() : default;
        }
        throw ReadError(root);
    }

    internal static T? Call<T>(ClientHandle? client, string method, object? payload)
    {
        var value = Call(client, method, payload);
        if (value.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined)
        {
            return default;
        }
        return value.Deserialize<T>(Json);
    }

    internal static NovelAiException ReadError(JsonElement root)
    {
        if (!root.TryGetProperty("error", out var error))
        {
            return new NovelAiException("internal", "the native library reported an error without details", null, null, null);
        }
        return new NovelAiException(
            error.GetProperty("kind").GetString() ?? "internal",
            error.GetProperty("reason").GetString() ?? "unknown failure",
            error.TryGetProperty("code", out var code) ? code.GetString() : null,
            error.TryGetProperty("explanation", out var explanation) ? explanation.GetString() : null,
            error.TryGetProperty("status", out var status) ? status.GetUInt16() : null);
    }

    internal static ClientHandle NewClient(string payload)
    {
        var error = default(Native.Buffer);
        var handle = Native.nai_client_new(payload, ref error);
        if (!handle.IsInvalid)
        {
            return handle;
        }
        handle.Dispose();
        if (error.Data == IntPtr.Zero)
        {
            throw new NovelAiException("internal", "the native library rejected the client without details", null, null, null);
        }
        var bytes = Read(ref error);
        using var document = JsonDocument.Parse(bytes);
        throw ReadError(document.RootElement);
    }

    private static byte[] Read(ref Native.Buffer buffer)
    {
        try
        {
            var length = checked((int)buffer.Length);
            var bytes = new byte[length];
            if (length > 0)
            {
                System.Runtime.InteropServices.Marshal.Copy(buffer.Data, bytes, 0, length);
            }
            return bytes;
        }
        finally
        {
            Native.nai_buffer_free(ref buffer);
        }
    }
}
