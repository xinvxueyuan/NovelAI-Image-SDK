//! Types crossing the UniFFI boundary.
//!
//! Records are plain data; the conversions that matter live beside the client
//! impl in [`super`].

use novelai_image_sdk::auth::Credentials as CoreCredentials;
use novelai_image_sdk::spec::GenerationRequestSpec;
use serde::Serialize;

use super::SdkError;

/// An access token or a username/password pair.
#[derive(Clone, uniffi::Record)]
#[uniffi::export(Debug, Display)]
pub struct Credentials {
    /// A pre-issued NovelAI access token.
    pub token: Option<String>,
    /// The account email/username.
    pub username: Option<String>,
    /// The account password (used to derive the login key; never stored).
    pub password: Option<String>,
}

impl std::fmt::Display for Credentials {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        // Never format field contents, even for a partially filled record.
        f.write_str(if self.token.is_some() {
            "Credentials::Token"
        } else {
            "Credentials::Password"
        })
    }
}

impl std::fmt::Debug for Credentials {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        std::fmt::Display::fmt(self, f)
    }
}

impl Credentials {
    pub(super) fn to_core(&self) -> Result<CoreCredentials, SdkError> {
        let credentials = match (&self.token, &self.username, &self.password) {
            (Some(token), _, _) => CoreCredentials::token(token.clone()),
            (None, Some(username), Some(password)) => {
                CoreCredentials::password(username.clone(), password.clone())
            }
            _ => {
                return Err(SdkError::Validation {
                    reason: "provide a token or a complete username/password pair".into(),
                    code: None,
                    explanation: None,
                });
            }
        };
        credentials.validate().map_err(SdkError::from)?;
        Ok(credentials)
    }
}

/// Client configuration. Empty fields take the SDK defaults.
#[derive(Debug, Clone, Default, uniffi::Record)]
pub struct ClientOptions {
    /// Override the image host (default `https://image.novelai.net`).
    pub image_base_url: Option<String>,
    /// Override the account host.
    pub account_base_url: Option<String>,
    /// Override the legacy host for `/ai/annotate-image`.
    pub legacy_image_base_url: Option<String>,
    /// Per-request timeout in seconds (default 120).
    pub timeout_secs: Option<u64>,
    /// Vibe cache capacity (default 64).
    pub vibe_cache_entries: Option<u32>,
}

impl ClientOptions {
    pub(super) fn to_overrides(&self) -> novelai_image_sdk::config::ConfigOverrides {
        novelai_image_sdk::config::ConfigOverrides {
            image_base_url: self.image_base_url.clone(),
            account_base_url: self.account_base_url.clone(),
            legacy_image_base_url: self.legacy_image_base_url.clone(),
            timeout: self.timeout_secs.map(std::time::Duration::from_secs),
            vibe_cache_entries: self.vibe_cache_entries.map(|value| value as usize),
        }
    }
}

/// An image returned by NovelAI.
#[derive(Debug, Clone, uniffi::Record)]
pub struct Image {
    /// Suggested filename.
    pub filename: String,
    /// Raw PNG or JPEG bytes.
    pub data: Vec<u8>,
}

/// A streaming-generation event.
#[derive(Debug, Clone, uniffi::Record)]
pub struct GenerationEvent {
    /// `intermediate` or `final`.
    pub event_type: String,
    /// Sample index.
    pub sample_index: i64,
    /// Sampling step.
    pub step_index: i64,
    /// Generation id.
    pub generation_id: String,
    /// Noise sigma.
    pub sigma: f64,
    /// The image at this step.
    pub image: Image,
}

/// One tag suggested by the tagger.
#[derive(Debug, Clone, uniffi::Record)]
pub struct TagSuggestion {
    /// The tag text.
    pub tag: String,
    /// Co-occurrence count.
    pub count: i64,
    /// Confidence in `0.0..=1.0`.
    pub confidence: f64,
}

/// Model capability information (mirrors `novelai://models`).
#[derive(Debug, Clone, uniffi::Record)]
pub struct ModelInfo {
    /// The wire id (`nai-diffusion-4-5-full`).
    pub id: String,
    /// Structured-prompt (V4+) model.
    pub is_v4: bool,
    /// V5 family.
    pub is_v5: bool,
    /// Accepts an inpainting mask.
    pub inpaint: bool,
    /// Supports vibe transfer.
    pub supports_vibe: bool,
    /// Supports standalone upscaling.
    pub supports_upscale: bool,
    /// NovelAI `params_version`.
    pub params_version: u8,
    /// Quality tags appended to the prompt.
    pub quality_tags: String,
    /// The four undesired-content presets.
    pub uc_presets: Vec<String>,
}

/// A generation request. Every field is optional; the core builder applies
/// the documented defaults, then the same validation the Python reference
/// performs.
#[derive(Debug, Clone, Default, Serialize, uniffi::Record)]
#[serde(default)]
pub struct GenerationRequest {
    /// The positive prompt (required).
    pub prompt: String,
    /// Base caption for structured-prompt models.
    pub base_caption: Option<String>,
    /// Model id; defaults to `nai-diffusion-4-5-full`.
    pub model: Option<String>,
    /// `generate`, `img2img`, or `infill`.
    pub action: Option<String>,
    /// Undesired content.
    pub negative_prompt: Option<String>,
    /// Width in pixels (rounded up to a multiple of 64).
    pub width: Option<u32>,
    /// Height in pixels.
    pub height: Option<u32>,
    /// Number of samples.
    pub n_samples: Option<u32>,
    /// Sampling steps.
    pub steps: Option<u32>,
    /// Guidance scale.
    pub scale: Option<f64>,
    /// Sampler wire id.
    pub sampler: Option<String>,
    /// Seed (`0` = provider-random).
    pub seed: Option<u32>,
    /// img2img extra noise seed (random when absent).
    pub extra_noise_seed: Option<u32>,
    /// Noise schedule wire id.
    pub noise_schedule: Option<String>,
    /// Append quality tags.
    pub quality: Option<bool>,
    /// Undesired-content preset index (`0..=3`).
    pub uc_preset: Option<u8>,
    /// Enable dynamic thresholding (V3 family).
    #[uniffi(default = None)]
    pub dynamic_thresholding: Option<bool>,
    /// CFG rescale (`0.0..=1.0`).
    pub cfg_rescale: Option<f64>,
    /// SMEA toggle (V4+ only).
    #[uniffi(default = None)]
    pub smea: Option<bool>,
    /// Dynamic SMEA toggle (V4+ only).
    #[uniffi(default = None)]
    pub smea_dynamic: Option<bool>,
    /// Automatic SMEA (V4+ only).
    #[uniffi(default = None)]
    pub auto_smea: Option<bool>,
    /// Source image, base64.
    pub image: Option<String>,
    /// Inpainting mask, base64.
    pub mask: Option<String>,
    /// img2img denoise strength.
    pub strength: Option<f64>,
    /// img2img noise.
    pub noise: Option<f64>,
    /// Include the source image in the response.
    #[uniffi(default = None)]
    pub add_original_image: Option<bool>,
    /// ControlNet conditioning strength (`0.1..=2.0`).
    #[uniffi(default = None)]
    pub controlnet_strength: Option<f64>,
    /// ControlNet conditioning image, base64.
    #[uniffi(default = None)]
    pub controlnet_condition: Option<String>,
    /// ControlNet model name.
    #[uniffi(default = None)]
    pub controlnet_model: Option<String>,
    /// Vibe reference tokens.
    pub references: Option<Vec<String>>,
    /// Per-reference information-extracted values.
    pub reference_information: Option<Vec<f64>>,
    /// Per-reference strength values.
    #[uniffi(default = None)]
    pub reference_strengths: Option<Vec<f64>>,
    /// Additional character prompts (V4+).
    #[uniffi(default = None)]
    pub character_prompts: Option<Vec<CharacterPrompt>>,
    /// Use per-character coordinates (V4+).
    #[uniffi(default = None)]
    pub use_coords: Option<bool>,
    /// Preserve prompt order (V4+).
    #[uniffi(default = None)]
    pub use_order: Option<bool>,
    /// Legacy UC ordering (V4+).
    #[uniffi(default = None)]
    pub legacy_uc: Option<bool>,
    /// Normalize reference strengths (V4+).
    #[uniffi(default = None)]
    pub normalize_reference_strengths: Option<bool>,
    /// Reproduce the euler-ancestral quirk (V4+).
    #[uniffi(default = None)]
    pub deliberate_euler_ancestral_bug: Option<bool>,
    /// Prefer Brownian noise (V4+).
    #[uniffi(default = None)]
    pub prefer_brownian: Option<bool>,
    /// Skip CFG above this sigma.
    #[uniffi(default = None)]
    pub skip_cfg_above_sigma: Option<u32>,
    /// Legacy prompt ordering (V3).
    #[uniffi(default = None)]
    pub legacy: Option<bool>,
    /// Legacy V3 extend prompt handling.
    #[uniffi(default = None)]
    pub legacy_v3_extend: Option<bool>,
    /// img2img strength applied by inpaint.
    #[uniffi(default = None)]
    pub inpaint_img2img_strength: Option<u8>,
    /// Apply straight alpha (V5).
    #[uniffi(default = None)]
    pub straight_alpha: Option<bool>,
    /// Estimate cost only (relaxes the image/mask requirements).
    pub estimate_only: Option<bool>,
}

impl GenerationRequest {
    pub(super) fn to_core(
        &self,
        client: &novelai_image_sdk::client::NovelAiClient,
    ) -> Result<novelai_image_sdk::models::GenerationRequest, SdkError> {
        let json = serde_json::to_vec(self).map_err(|error| SdkError::Validation {
            reason: format!("request is not serializable: {error}"),
            code: None,
            explanation: None,
        })?;
        let spec: GenerationRequestSpec =
            serde_json::from_slice(&json).map_err(|error| SdkError::Validation {
                reason: format!("request shape mismatch: {error}"),
                code: None,
                explanation: None,
            })?;
        client.resolve_request(spec).map_err(SdkError::from)
    }
}

/// One additional character's prompt and placement (V4+).
#[derive(Debug, Clone, Default, Serialize, uniffi::Record)]
#[serde(default)]
pub struct CharacterPrompt {
    /// The character prompt text (required, non-blank).
    pub prompt: String,
    /// Per-character undesired content.
    pub negative_prompt: String,
    /// Horizontal position (`0.1..=0.9`).
    pub x: f64,
    /// Vertical position (`0.1..=0.9`).
    pub y: f64,
    /// Whether the character is active.
    pub enabled: bool,
}

/// A settled, validated request — what the client will actually send.
///
/// The random `extra_noise_seed` is filled in here and returned, so callers can
/// log or replay it.
#[derive(Debug, Clone, uniffi::Record)]
pub struct ResolvedRequest {
    /// Image width after rounding up to a multiple of 64.
    pub width: u32,
    /// Image height after rounding.
    pub height: u32,
    /// The effective img2img strength.
    pub strength: Option<f64>,
    /// The effective img2img noise.
    pub noise: Option<f64>,
    /// The resolved extra noise seed.
    pub extra_noise_seed: Option<u32>,
    /// The prompt including quality tags.
    pub effective_prompt: String,
    /// The negative prompt including the UC preset.
    pub effective_negative_prompt: String,
    /// The condensed JSON payload that will be sent.
    pub payload_json: String,
}

/// An Anlas price estimate.
#[derive(Debug, Clone, uniffi::Record)]
pub struct AnlasEstimate {
    /// The estimated cost in Anlas.
    pub anlas: u32,
}
