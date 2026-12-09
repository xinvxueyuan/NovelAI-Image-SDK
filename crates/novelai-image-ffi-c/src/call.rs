//! Method dispatch and the client-backed calls.

use novelai_image_sdk::auth::Credentials;
use novelai_image_sdk::blocking::BlockingNovAiClient;
use novelai_image_sdk::config::{ClientConfig, ConfigOverrides};
use novelai_image_sdk::constants as core;
use novelai_image_sdk::spec::GenerationRequestSpec;
use serde::Deserialize;
use serde::de::DeserializeOwned;
use serde_json::{Value, json};
use std::time::Duration;

use crate::NaiClient;
use crate::json::{self, Failure};

type Outcome = Result<Value, Failure>;

pub(crate) fn new_client(payload: Option<&str>) -> Result<BlockingNovAiClient, Failure> {
    let spec: ClientSpec = parse(payload)?;
    let credentials = spec.credentials.into_core()?;
    let mut config = ClientConfig::new(credentials);
    if let Some(options) = spec.options {
        config.apply_overrides(options.into_overrides());
    }
    BlockingNovAiClient::new(config).map_err(|error| json::from_core(&error))
}

pub(crate) fn dispatch(client: Option<&NaiClient>, method: &str, payload: Option<&str>) -> Outcome {
    match method {
        "version" => Ok(json!(novelai_image_sdk::VERSION)),
        "list_models" => Ok(models()),
        "error_explanation" => error_explanation(payload),
        "derive_access_key" => derive_access_key(payload),
        "browser_headers" => Ok(headers()),
        _ => {
            let client = client.ok_or_else(|| {
                json::failure(
                    "validation",
                    format!("`{method}` needs a client; call nai_client_new first"),
                    None,
                )
            })?;
            client_call(&client.client, method, payload)
        }
    }
}

fn models() -> Value {
    Value::Array(
        core::Model::ALL
            .iter()
            .map(|model| {
                json!({
                    "id": model.as_wire(),
                    "is_v4": model.is_v4(),
                    "is_v5": model.is_v5(),
                    "inpaint": model.is_inpaint(),
                    "supports_vibe": model.supports_vibe(),
                    "supports_upscale": model.supports_upscale(),
                    "params_version": model.params_version(),
                    "quality_tags": core::quality_tags(*model),
                    "uc_presets": core::uc_presets(*model),
                })
            })
            .collect(),
    )
}

fn error_explanation(payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        code: u16,
    }
    let input: Input = parse(payload)?;
    let code = novelai_image_sdk::error::ErrorCode::Http(input.code);
    Ok(json!(novelai_image_sdk::error::explain(Some(&code))))
}

fn derive_access_key(payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        username: String,
        password: String,
    }
    let input: Input = parse(payload)?;
    novelai_image_sdk::auth::derive_access_key(&input.username, &input.password)
        .map(|key| json!(key))
        .map_err(|error| json::from_core(&error))
}

fn headers() -> Value {
    let mut map = serde_json::Map::new();
    for (name, value) in novelai_image_sdk::browser::browser_headers() {
        map.insert(name.to_owned(), json!(value));
    }
    Value::Object(map)
}

fn client_call(client: &BlockingNovAiClient, method: &str, payload: Option<&str>) -> Outcome {
    match method {
        "generate" => generate(client, payload),
        "collect_generation" => collect(client, payload),
        "resolve_request" => resolve(client, payload),
        "estimate_anlas_cost" => estimate(client, payload),
        "encode_vibe" => encode_vibe(client, payload),
        "upscale" => upscale(client, payload),
        "annotate" => annotate(client, payload),
        "director" => director(client, payload),
        "suggest_tags" => suggest_tags(client, payload),
        "get_subscription" => client
            .get_subscription()
            .map(Value::Object)
            .map_err(|error| json::from_core(&error)),
        "get_user_data" => client
            .get_user_data()
            .map(Value::Object)
            .map_err(|error| json::from_core(&error)),
        other => Err(json::failure(
            "validation",
            format!("unknown method `{other}`"),
            None,
        )),
    }
}

fn generate(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    let request = request(client, payload)?;
    let images = client
        .generate(&request)
        .map_err(|error| json::from_core(&error))?;
    Ok(Value::Array(images.iter().map(json::image_value).collect()))
}

fn collect(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        request: GenerationRequestSpec,
        max_events: Option<u32>,
    }
    let input: Input = parse(payload)?;
    let request = into_request(client, input.request)?;
    let events = client
        .collect_generation(&request, input.max_events)
        .map_err(|error| json::from_core(&error))?;
    Ok(Value::Array(
        events
            .iter()
            .map(|event| {
                json!({
                    "event_type": event.event_type,
                    "sample_index": event.sample_index,
                    "step_index": event.step_index,
                    "generation_id": event.generation_id,
                    "sigma": event.sigma,
                    "image": json::image_value(&event.image),
                })
            })
            .collect(),
    ))
}

fn resolve(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    let request = request(client, payload)?;
    let payload = novelai_image_sdk::payload::build_generation_payload(&request);
    Ok(json!({
        "width": request.width,
        "height": request.height,
        "strength": request.strength,
        "noise": request.noise,
        "extra_noise_seed": request.extra_noise_seed,
        "effective_prompt": request.effective_prompt(),
        "effective_negative_prompt": request.effective_negative_prompt(),
        "payload": payload,
    }))
}

fn estimate(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        request: GenerationRequestSpec,
        #[serde(default)]
        opus: bool,
    }
    let input: Input = parse(payload)?;
    let request = into_request(client, input.request)?;
    Ok(json!({ "anlas": request.estimate_anlas_cost(input.opus) }))
}

fn encode_vibe(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        reference: String,
        information_extracted: f64,
        model: Option<String>,
    }
    let input: Input = parse(payload)?;
    let model = vocabulary::<core::Model>(input.model.as_deref())?.unwrap_or(core::Model::V4_5);
    client
        .encode_vibe(&input.reference, input.information_extracted, model)
        .map(|token| json!(token))
        .map_err(|error| json::from_core(&error))
}

fn upscale(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        image_base64: String,
        #[serde(default = "default_factor")]
        factor: u32,
        model: Option<String>,
    }
    let input: Input = parse(payload)?;
    let image = decode(&input.image_base64)?;
    let model = vocabulary::<core::Model>(input.model.as_deref())?;
    client
        .upscale(&image, input.factor, model)
        .map(|image| json::image_value(&image))
        .map_err(|error| json::from_core(&error))
}

fn annotate(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        image_base64: String,
        model: String,
    }
    let input: Input = parse(payload)?;
    let image = decode(&input.image_base64)?;
    let model = input
        .model
        .parse::<core::ControlNetModel>()
        .map_err(|error| json::from_core(&error))?;
    client
        .annotate(&image, model)
        .map(|image| json::image_value(&image))
        .map_err(|error| json::from_core(&error))
}

fn director(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        tool: String,
        image_base64: String,
        #[serde(default)]
        prompt: String,
        #[serde(default)]
        defry: u32,
        emotion: Option<String>,
        #[serde(default = "default_emotion_level")]
        emotion_level: u8,
    }
    let input: Input = parse(payload)?;
    let image = decode(&input.image_base64)?;
    let tool = input
        .tool
        .parse::<core::DirectorTool>()
        .map_err(|error| json::from_core(&error))?;
    let emotion = vocabulary::<core::Emotion>(input.emotion.as_deref())?;
    let level = core::EmotionLevel::try_from(input.emotion_level)
        .map_err(|error| json::from_core(&error))?;
    client
        .director(tool, &image, &input.prompt, input.defry, emotion, level)
        .map(|image| json::image_value(&image))
        .map_err(|error| json::from_core(&error))
}

fn suggest_tags(client: &BlockingNovAiClient, payload: Option<&str>) -> Outcome {
    #[derive(Deserialize)]
    struct Input {
        prompt: String,
        model: Option<String>,
        language: Option<String>,
    }
    let input: Input = parse(payload)?;
    let model = vocabulary::<core::Model>(input.model.as_deref())?.unwrap_or(core::Model::V4_5);
    let language = input.language.unwrap_or_else(|| "en".to_owned());
    client
        .suggest_tags(&input.prompt, model, &language)
        .map(|tags| Value::Array(tags.into_iter().map(Value::Object).collect()))
        .map_err(|error| json::from_core(&error))
}

fn request(
    client: &BlockingNovAiClient,
    payload: Option<&str>,
) -> Result<novelai_image_sdk::models::GenerationRequest, Failure> {
    into_request(client, parse(payload)?)
}

fn into_request(
    client: &BlockingNovAiClient,
    spec: GenerationRequestSpec,
) -> Result<novelai_image_sdk::models::GenerationRequest, Failure> {
    client
        .inner()
        .resolve_request(spec)
        .map_err(|error| json::from_core(&error))
}

fn vocabulary<T: std::str::FromStr>(value: Option<&str>) -> Result<Option<T>, Failure>
where
    T::Err: Into<novelai_image_sdk::error::Error>,
{
    value
        .map(|text| {
            text.parse::<T>()
                .map_err(|error| json::from_core(&error.into()))
        })
        .transpose()
}

fn decode(value: &str) -> Result<Vec<u8>, Failure> {
    base64::Engine::decode(&base64::engine::general_purpose::STANDARD, value).map_err(|error| {
        json::failure(
            "validation",
            format!("image_base64 is not valid base64: {error}"),
            None,
        )
    })
}

fn parse<T: DeserializeOwned>(payload: Option<&str>) -> Result<T, Failure> {
    let text = payload
        .ok_or_else(|| json::failure("validation", "this method needs a JSON payload", None))?;
    serde_json::from_str(text)
        .map_err(|error| json::failure("validation", format!("invalid payload: {error}"), None))
}

fn default_factor() -> u32 {
    4
}

fn default_emotion_level() -> u8 {
    1
}

#[derive(Deserialize)]
struct ClientSpec {
    credentials: CredentialsSpec,
    #[serde(default)]
    options: Option<OptionsSpec>,
}

#[derive(Deserialize)]
struct CredentialsSpec {
    token: Option<String>,
    username: Option<String>,
    password: Option<String>,
}

impl CredentialsSpec {
    fn into_core(self) -> Result<Credentials, Failure> {
        let credentials = match (self.token, self.username, self.password) {
            (Some(token), _, _) => Credentials::token(token),
            (None, Some(username), Some(password)) => Credentials::password(username, password),
            _ => {
                return Err(json::failure(
                    "validation",
                    "provide a token or a complete username/password pair",
                    None,
                ));
            }
        };
        credentials
            .validate()
            .map_err(|error| json::from_core(&error))?;
        Ok(credentials)
    }
}

#[derive(Deserialize)]
struct OptionsSpec {
    image_base_url: Option<String>,
    account_base_url: Option<String>,
    legacy_image_base_url: Option<String>,
    timeout_secs: Option<u64>,
    vibe_cache_entries: Option<u32>,
}

impl OptionsSpec {
    fn into_overrides(self) -> ConfigOverrides {
        ConfigOverrides {
            image_base_url: self.image_base_url,
            account_base_url: self.account_base_url,
            legacy_image_base_url: self.legacy_image_base_url,
            timeout: self.timeout_secs.map(Duration::from_secs),
            vibe_cache_entries: self.vibe_cache_entries.map(|value| value as usize),
        }
    }
}
