//! Envelopes, error mapping and JSON helpers.

use novelai_image_sdk::error::Error;
use novelai_image_sdk::response::NovelAIImage;
use serde_json::{Value, json};

/// A failure ready to be placed in the error envelope.
pub(crate) struct Failure {
    kind: &'static str,
    reason: String,
    code: Option<String>,
    explanation: Option<String>,
    status: Option<u16>,
}

impl Failure {
    pub(crate) fn to_value(&self) -> Value {
        let mut error = json!({
            "kind": self.kind,
            "reason": self.reason,
        });
        if let Some(code) = &self.code {
            error["code"] = json!(code);
        }
        if let Some(explanation) = &self.explanation {
            error["explanation"] = json!(explanation);
        }
        if let Some(status) = self.status {
            error["status"] = json!(status);
        }
        error
    }
}

pub(crate) fn failure(
    kind: &'static str,
    reason: impl Into<String>,
    code: Option<String>,
) -> Failure {
    Failure {
        kind,
        reason: reason.into(),
        code,
        explanation: None,
        status: None,
    }
}

pub(crate) fn ok_envelope(value: Value) -> Vec<u8> {
    serialize(&json!({"ok": true, "value": value}))
}

pub(crate) fn error_envelope(error: &Failure) -> Vec<u8> {
    serialize(&json!({"ok": false, "error": error.to_value()}))
}

pub(crate) fn panic_envelope() -> Vec<u8> {
    error_envelope(&failure(
        "internal",
        "the SDK panicked; this is a bug, please report it",
        None,
    ))
}

fn serialize(value: &Value) -> Vec<u8> {
    serde_json::to_vec(value).unwrap_or_else(|error| {
        format!(
            r#"{{"ok":false,"error":{{"kind":"internal","reason":"failed to serialize a response: {}"}}}}"#,
            error.to_string().replace('"', "'")
        )
        .into_bytes()
    })
}

/// Map a core error onto the same taxonomy the UniFFI and napi boundaries use.
pub(crate) fn from_core(error: &Error) -> Failure {
    let (kind, code, explanation, status) = match error {
        Error::Validation {
            code, explanation, ..
        } => ("validation", code, explanation, None),
        Error::Authentication {
            code, explanation, ..
        } => ("authentication", code, explanation, None),
        Error::MissingToken { .. } => ("missing-token", &None, &None, None),
        Error::InsufficientCredits {
            code, explanation, ..
        } => ("insufficient-credits", code, explanation, None),
        Error::Concurrency {
            code, explanation, ..
        } => ("concurrency", code, explanation, None),
        Error::Provider {
            status,
            code,
            explanation,
            ..
        } => ("provider", code, explanation, *status),
        Error::Timeout { .. } => ("timeout", &None, &None, None),
        Error::Transport { .. } => ("transport", &None, &None, None),
        Error::Response { .. } => ("response", &None, &None, None),
        Error::Image { .. } => ("image", &None, &None, None),
        Error::Config { .. } => ("config", &None, &None, None),
        _ => ("provider", &None, &None, None),
    };
    Failure {
        kind,
        // `Display` includes the ` [code X: explanation]` suffix, which is the
        // contract every other binding exposes.
        reason: error.to_string(),
        code: code.as_ref().map(ToString::to_string),
        explanation: explanation.clone(),
        status,
    }
}

pub(crate) fn image_value(image: &NovelAIImage) -> Value {
    json!({
        "filename": image.filename,
        "data_base64": base64::Engine::encode(
            &base64::engine::general_purpose::STANDARD,
            &image.data,
        ),
    })
}
