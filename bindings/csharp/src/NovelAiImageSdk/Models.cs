using System.Text.Json.Serialization;

namespace NovelAiImageSdk;

/// <summary>One additional character's prompt.</summary>
public sealed class CharacterPrompt
{
    [JsonPropertyName("prompt")] public string Prompt { get; set; } = "";
    [JsonPropertyName("negative_prompt")] public string? NegativePrompt { get; set; }
    [JsonPropertyName("x")] public double? X { get; set; }
    [JsonPropertyName("y")] public double? Y { get; set; }
    [JsonPropertyName("enabled")] public bool? Enabled { get; set; }
}

/// <summary>A generation request. Omitted fields take the documented defaults.</summary>
public sealed class GenerationRequest
{
    [JsonPropertyName("prompt")] public string Prompt { get; set; } = "";
    [JsonPropertyName("base_caption")] public string? BaseCaption { get; set; }
    [JsonPropertyName("model")] public string? Model { get; set; }
    [JsonPropertyName("action")] public string? Action { get; set; }
    [JsonPropertyName("negative_prompt")] public string? NegativePrompt { get; set; }
    [JsonPropertyName("width")] public uint? Width { get; set; }
    [JsonPropertyName("height")] public uint? Height { get; set; }
    [JsonPropertyName("n_samples")] public uint? NSamples { get; set; }
    [JsonPropertyName("steps")] public uint? Steps { get; set; }
    [JsonPropertyName("scale")] public double? Scale { get; set; }
    [JsonPropertyName("sampler")] public string? Sampler { get; set; }
    [JsonPropertyName("seed")] public uint? Seed { get; set; }
    [JsonPropertyName("extra_noise_seed")] public uint? ExtraNoiseSeed { get; set; }
    [JsonPropertyName("noise_schedule")] public string? NoiseSchedule { get; set; }
    [JsonPropertyName("quality")] public bool? Quality { get; set; }
    [JsonPropertyName("uc_preset")] public byte? UcPreset { get; set; }
    [JsonPropertyName("dynamic_thresholding")] public bool? DynamicThresholding { get; set; }
    [JsonPropertyName("cfg_rescale")] public double? CfgRescale { get; set; }
    [JsonPropertyName("smea")] public bool? Smea { get; set; }
    [JsonPropertyName("smea_dynamic")] public bool? SmeaDynamic { get; set; }
    [JsonPropertyName("auto_smea")] public bool? AutoSmea { get; set; }
    [JsonPropertyName("image")] public string? Image { get; set; }
    [JsonPropertyName("mask")] public string? Mask { get; set; }
    [JsonPropertyName("strength")] public double? Strength { get; set; }
    [JsonPropertyName("noise")] public double? Noise { get; set; }
    [JsonPropertyName("add_original_image")] public bool? AddOriginalImage { get; set; }
    [JsonPropertyName("controlnet_strength")] public double? ControlNetStrength { get; set; }
    [JsonPropertyName("controlnet_condition")] public string? ControlNetCondition { get; set; }
    [JsonPropertyName("controlnet_model")] public string? ControlNetModel { get; set; }
    [JsonPropertyName("references")] public List<string>? References { get; set; }
    [JsonPropertyName("reference_information")] public List<double>? ReferenceInformation { get; set; }
    [JsonPropertyName("reference_strengths")] public List<double>? ReferenceStrengths { get; set; }
    [JsonPropertyName("character_prompts")] public List<CharacterPrompt>? CharacterPrompts { get; set; }
    [JsonPropertyName("use_coords")] public bool? UseCoords { get; set; }
    [JsonPropertyName("use_order")] public bool? UseOrder { get; set; }
    [JsonPropertyName("legacy_uc")] public bool? LegacyUc { get; set; }
    [JsonPropertyName("normalize_reference_strengths")] public bool? NormalizeReferenceStrengths { get; set; }
    [JsonPropertyName("deliberate_euler_ancestral_bug")] public bool? DeliberateEulerAncestralBug { get; set; }
    [JsonPropertyName("prefer_brownian")] public bool? PreferBrownian { get; set; }
    [JsonPropertyName("skip_cfg_above_sigma")] public uint? SkipCfgAboveSigma { get; set; }
    [JsonPropertyName("legacy")] public bool? Legacy { get; set; }
    [JsonPropertyName("legacy_v3_extend")] public bool? LegacyV3Extend { get; set; }
    [JsonPropertyName("inpaint_img2img_strength")] public byte? InpaintImg2ImgStrength { get; set; }
    [JsonPropertyName("straight_alpha")] public bool? StraightAlpha { get; set; }
    [JsonPropertyName("estimate_only")] public bool? EstimateOnly { get; set; }
}

/// <summary>One generated or processed image.</summary>
public sealed class Image
{
    [JsonPropertyName("filename")] public string Filename { get; set; } = "";
    [JsonPropertyName("data_base64")] public string DataBase64 { get; set; } = "";
}

/// <summary>One buffered streaming event.</summary>
public sealed class GenerationEvent
{
    [JsonPropertyName("event_type")] public string EventType { get; set; } = "";
    [JsonPropertyName("sample_index")] public long SampleIndex { get; set; }
    [JsonPropertyName("step_index")] public long StepIndex { get; set; }
    [JsonPropertyName("generation_id")] public string GenerationId { get; set; } = "";
    [JsonPropertyName("sigma")] public double Sigma { get; set; }
    [JsonPropertyName("image")] public Image Image { get; set; } = new();
}

/// <summary>One tagger suggestion.</summary>
public sealed class TagSuggestion
{
    [JsonPropertyName("tag")] public string Tag { get; set; } = "";
    [JsonPropertyName("count")] public long Count { get; set; }
    [JsonPropertyName("confidence")] public double Confidence { get; set; }
}

/// <summary>One entry in the model catalog.</summary>
public sealed class ModelInfo
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("is_v4")] public bool IsV4 { get; set; }
    [JsonPropertyName("is_v5")] public bool IsV5 { get; set; }
    [JsonPropertyName("inpaint")] public bool Inpaint { get; set; }
    [JsonPropertyName("supports_vibe")] public bool SupportsVibe { get; set; }
    [JsonPropertyName("supports_upscale")] public bool SupportsUpscale { get; set; }
    [JsonPropertyName("params_version")] public byte ParamsVersion { get; set; }
    [JsonPropertyName("quality_tags")] public string QualityTags { get; set; } = "";
    [JsonPropertyName("uc_presets")] public List<string> UcPresets { get; set; } = new();
}

/// <summary>A validated request with defaults applied.</summary>
public sealed class ResolvedRequest
{
    [JsonPropertyName("width")] public uint Width { get; set; }
    [JsonPropertyName("height")] public uint Height { get; set; }
    [JsonPropertyName("strength")] public double? Strength { get; set; }
    [JsonPropertyName("noise")] public double? Noise { get; set; }
    [JsonPropertyName("extra_noise_seed")] public uint? ExtraNoiseSeed { get; set; }
    [JsonPropertyName("effective_prompt")] public string EffectivePrompt { get; set; } = "";
    [JsonPropertyName("effective_negative_prompt")] public string EffectiveNegativePrompt { get; set; } = "";
    [JsonPropertyName("payload")] public System.Text.Json.JsonElement Payload { get; set; }
}

/// <summary>A token or a username/password pair.</summary>
public sealed class Credentials
{
    [JsonPropertyName("token")] public string? Token { get; set; }
    [JsonPropertyName("username")] public string? Username { get; set; }
    [JsonPropertyName("password")] public string? Password { get; set; }

    public static Credentials FromToken(string token) => new() { Token = token };
    public static Credentials FromPassword(string username, string password) =>
        new() { Username = username, Password = password };
}

/// <summary>Overrides for the client defaults.</summary>
public sealed class ClientOptions
{
    [JsonPropertyName("image_base_url")] public string? ImageBaseUrl { get; set; }
    [JsonPropertyName("account_base_url")] public string? AccountBaseUrl { get; set; }
    [JsonPropertyName("legacy_image_base_url")] public string? LegacyImageBaseUrl { get; set; }
    [JsonPropertyName("timeout_secs")] public ulong? TimeoutSecs { get; set; }
    [JsonPropertyName("vibe_cache_entries")] public uint? VibeCacheEntries { get; set; }
}
