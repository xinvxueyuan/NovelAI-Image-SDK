package novelai

// CharacterPrompt is one additional character's prompt.
type CharacterPrompt struct {
	Prompt         string  `json:"prompt"`
	NegativePrompt string  `json:"negative_prompt,omitempty"`
	X              float64 `json:"x,omitempty"`
	Y              float64 `json:"y,omitempty"`
	Enabled        *bool   `json:"enabled,omitempty"`
}

// GenerationRequest mirrors the 45-field host request. Omitted fields take the
// documented defaults, exactly like the Python, Kotlin, Swift and Node
// bindings.
type GenerationRequest struct {
	Prompt                      string            `json:"prompt"`
	BaseCaption                 *string           `json:"base_caption,omitempty"`
	Model                       *string           `json:"model,omitempty"`
	Action                      *string           `json:"action,omitempty"`
	NegativePrompt              *string           `json:"negative_prompt,omitempty"`
	Width                       *uint32           `json:"width,omitempty"`
	Height                      *uint32           `json:"height,omitempty"`
	NSamples                    *uint32           `json:"n_samples,omitempty"`
	Steps                       *uint32           `json:"steps,omitempty"`
	Scale                       *float64          `json:"scale,omitempty"`
	Sampler                     *string           `json:"sampler,omitempty"`
	Seed                        *uint32           `json:"seed,omitempty"`
	ExtraNoiseSeed              *uint32           `json:"extra_noise_seed,omitempty"`
	NoiseSchedule               *string           `json:"noise_schedule,omitempty"`
	Quality                     *bool             `json:"quality,omitempty"`
	UCPreset                    *uint8            `json:"uc_preset,omitempty"`
	DynamicThresholding         *bool             `json:"dynamic_thresholding,omitempty"`
	CFGRescale                  *float64          `json:"cfg_rescale,omitempty"`
	SMEA                        *bool             `json:"smea,omitempty"`
	SMEADynamic                 *bool             `json:"smea_dynamic,omitempty"`
	AutoSMEA                    *bool             `json:"auto_smea,omitempty"`
	Image                       *string           `json:"image,omitempty"`
	Mask                        *string           `json:"mask,omitempty"`
	Strength                    *float64          `json:"strength,omitempty"`
	Noise                       *float64          `json:"noise,omitempty"`
	AddOriginalImage            *bool             `json:"add_original_image,omitempty"`
	ControlNetStrength          *float64          `json:"controlnet_strength,omitempty"`
	ControlNetCondition         *string           `json:"controlnet_condition,omitempty"`
	ControlNetModel             *string           `json:"controlnet_model,omitempty"`
	References                  []string          `json:"references,omitempty"`
	ReferenceInformation        []float64         `json:"reference_information,omitempty"`
	ReferenceStrengths          []float64         `json:"reference_strengths,omitempty"`
	CharacterPrompts            []CharacterPrompt `json:"character_prompts,omitempty"`
	UseCoords                   *bool             `json:"use_coords,omitempty"`
	UseOrder                    *bool             `json:"use_order,omitempty"`
	LegacyUC                    *bool             `json:"legacy_uc,omitempty"`
	NormalizeReferenceStrengths *bool             `json:"normalize_reference_strengths,omitempty"`
	DeliberateEulerAncestralBug *bool             `json:"deliberate_euler_ancestral_bug,omitempty"`
	PreferBrownian              *bool             `json:"prefer_brownian,omitempty"`
	SkipCFGAboveSigma           *uint32           `json:"skip_cfg_above_sigma,omitempty"`
	Legacy                      *bool             `json:"legacy,omitempty"`
	LegacyV3Extend              *bool             `json:"legacy_v3_extend,omitempty"`
	InpaintImg2ImgStrength      *uint8            `json:"inpaint_img2img_strength,omitempty"`
	StraightAlpha               *bool             `json:"straight_alpha,omitempty"`
	EstimateOnly                *bool             `json:"estimate_only,omitempty"`
}

// Image is one generated or processed image.
type Image struct {
	Filename   string `json:"filename"`
	DataBase64 string `json:"data_base64"`
}

// GenerationEvent is one buffered streaming event.
type GenerationEvent struct {
	EventType    string  `json:"event_type"`
	SampleIndex  int64   `json:"sample_index"`
	StepIndex    int64   `json:"step_index"`
	GenerationID string  `json:"generation_id"`
	Sigma        float64 `json:"sigma"`
	Image        Image   `json:"image"`
}

// TagSuggestion is one tagger suggestion.
type TagSuggestion struct {
	Tag        string  `json:"tag"`
	Count      int64   `json:"count"`
	Confidence float64 `json:"confidence"`
}

// ModelInfo is one entry in the model catalog.
type ModelInfo struct {
	ID              string   `json:"id"`
	IsV4            bool     `json:"is_v4"`
	IsV5            bool     `json:"is_v5"`
	Inpaint         bool     `json:"inpaint"`
	SupportsVibe    bool     `json:"supports_vibe"`
	SupportsUpscale bool     `json:"supports_upscale"`
	ParamsVersion   uint8    `json:"params_version"`
	QualityTags     string   `json:"quality_tags"`
	UCPresets       []string `json:"uc_presets"`
}

// ResolvedRequest is a validated request with defaults applied.
type ResolvedRequest struct {
	Width                   uint32   `json:"width"`
	Height                  uint32   `json:"height"`
	Strength                *float64 `json:"strength"`
	Noise                   *float64 `json:"noise"`
	ExtraNoiseSeed          *uint32  `json:"extra_noise_seed"`
	EffectivePrompt         string   `json:"effective_prompt"`
	EffectiveNegativePrompt string   `json:"effective_negative_prompt"`
	Payload                 any      `json:"payload"`
}

// Credentials is a token or a username/password pair.
type Credentials struct {
	Token    *string `json:"token,omitempty"`
	Username *string `json:"username,omitempty"`
	Password *string `json:"password,omitempty"`
}

// Options overrides the client defaults.
type Options struct {
	ImageBaseURL       *string `json:"image_base_url,omitempty"`
	AccountBaseURL     *string `json:"account_base_url,omitempty"`
	LegacyImageBaseURL *string `json:"legacy_image_base_url,omitempty"`
	TimeoutSecs        *uint64 `json:"timeout_secs,omitempty"`
	VibeCacheEntries   *uint32 `json:"vibe_cache_entries,omitempty"`
}
