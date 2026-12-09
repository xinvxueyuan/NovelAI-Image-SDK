using NovelAiImageSdk;

static void Check(bool condition, string message)
{
    if (!condition)
    {
        Console.Error.WriteLine($"FAIL: {message}");
        Environment.Exit(1);
    }
}

var version = NovelAi.Version();
Check(version.Length > 0, "version is empty");
Console.WriteLine($"version={version}");

var models = NovelAi.ListModels();
Check(models.Count == 15, $"expected 15 models, got {models.Count}");
Check(models[0].UcPresets.Count > 0, "model catalog is incomplete");
Console.WriteLine($"models={models.Count}");

var explanation = NovelAi.ErrorExplanation(401);
Check(explanation is not null && explanation.Contains("authentication"), "missing explanation");
Console.WriteLine($"explanation={explanation}");

var key = NovelAi.DeriveAccessKey("user", "pass");
Check(key.Length == 64, $"expected a 64-character key, got {key.Length}");

var headers = NovelAi.BrowserHeaders();
Check(headers.ContainsKey("User-Agent"), "missing User-Agent");
Console.WriteLine($"headers={headers.Count}");

using var client = NovelAiClient.Create(Credentials.FromToken(new string('a', 64)));
var anlas = client.EstimateAnlasCost(new GenerationRequest
{
    Prompt = "1girl",
    Width = 832,
    Height = 1216,
});
Check(anlas > 0, "expected a non-zero Anlas estimate");
Console.WriteLine($"anlas={anlas}");

try
{
    client.EstimateAnlasCost(new GenerationRequest { Prompt = "" });
    Check(false, "an empty prompt should be rejected");
}
catch (NovelAiException error)
{
    Check(error.Kind == "validation", $"unexpected error kind {error.Kind}");
    Console.WriteLine($"validation={error.Message}");
}

var resolved = client.ResolveRequest(new GenerationRequest
{
    Prompt = "1girl",
    Width = 832,
    Height = 1216,
});
Check(resolved.Width == 832 && resolved.EffectivePrompt.Length > 0, "resolve_request failed");

// Ordinary lifecycle: concurrent readers may finish while another owner
// closes the client. Further calls must fail in managed code.
var localRequest = new GenerationRequest { Prompt = "test", Width = 832, Height = 1216 };
Parallel.For(0, 8, _ => Check(client.ResolveRequest(localRequest).Width == 832, "concurrent resolve"));
await Task.WhenAll(
    Task.Run(() => { try { client.ResolveRequest(localRequest); } catch (ObjectDisposedException) { } }),
    Task.Run(client.Dispose),
    Task.Run(client.Dispose));
try
{
    client.ResolveRequest(localRequest);
    Check(false, "disposed client accepted a call");
}
catch (ObjectDisposedException) { }

Console.WriteLine("ok");
