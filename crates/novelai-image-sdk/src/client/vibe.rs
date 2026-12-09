//! Vibe reference preparation for generation.
use base64::Engine as _;
use serde_json::{Map, Value};
use sha2::Digest;

use super::{Endpoint, Error, GenerationRequest, Model, NovelAiClient};

impl NovelAiClient {
    /// Encode a vibe-transfer reference image into a reusable token.
    ///
    /// Pass the returned string unchanged in `GenerationRequest::references`.
    /// It is normally base64; a token indistinguishable from a raw image is escaped
    /// with `token:` so transferring it to another client never triggers encoding again.
    /// Results are cached (LRU) keyed by host, reference, information and
    /// model, so repeated generations reuse one encode call.
    pub async fn encode_vibe(
        &self,
        reference: &str,
        information_extracted: f64,
        model: Model,
    ) -> Result<String, Error> {
        let token = self
            .encode_vibe_wire(reference, information_extracted, model)
            .await?;
        Ok(match vibe_input(&token) {
            VibeInput::Image(_) => format!("token:{token}"),
            VibeInput::Token(_) => token,
        })
    }

    async fn encode_vibe_wire(
        &self,
        reference: &str,
        information_extracted: f64,
        model: Model,
    ) -> Result<String, Error> {
        let key = {
            let digest = sha2::Sha256::digest(
                format!(
                    "{}\0{}\0{}\0{}",
                    self.inner.config.image_base_url,
                    reference,
                    information_extracted,
                    model.as_wire()
                )
                .as_bytes(),
            );
            hex(&digest)
        };
        // Scope the guard so it is provably released before the network await.
        if let Some(cached) = {
            let mut cache = self
                .inner
                .vibe_cache
                .lock()
                .map_err(|_| Error::config("vibe cache lock poisoned"))?;
            cache.get(&key).cloned()
        } {
            return Ok(cached);
        }

        let mut body = Map::new();
        body.insert("image".into(), Value::from(reference));
        body.insert(
            "information_extracted".into(),
            Value::from(information_extracted),
        );
        body.insert("model".into(), Value::from(model.as_wire()));
        let content = self
            .request(
                wreq::Method::POST,
                &format!(
                    "{}{}",
                    self.inner.config.image_base_url,
                    Endpoint::EncodeVibe.as_str()
                ),
                true,
                Some(Value::Object(body)),
                None,
                super::body::BodyKind::Vibe,
            )
            .await?;
        let token = base64::engine::general_purpose::STANDARD.encode(&content);
        {
            let mut cache = self
                .inner
                .vibe_cache
                .lock()
                .map_err(|_| Error::config("vibe cache lock poisoned"))?;
            cache.put(key, token.clone());
        }
        Ok(token)
    }

    pub(super) async fn prepare_generation(
        &self,
        request: &GenerationRequest,
    ) -> Result<GenerationRequest, Error> {
        if request.estimate_only {
            return Err(Error::validation(
                "estimate-only requests cannot generate images",
            ));
        }
        let mut request = request.clone().normalize()?;
        if request.references.is_empty() {
            return Ok(request);
        }
        if request.model.is_v5() {
            return Err(Error::validation(
                "vibe transfer is not supported on V5 models yet",
            ));
        }
        if !request.model.supports_vibe() {
            return Err(Error::validation(
                "vibe transfer requires a supported V4 or V4.5 model",
            ));
        }
        let mut encoded = Vec::with_capacity(request.references.len());
        for (index, reference) in request.references.iter().enumerate() {
            let information = request
                .reference_information
                .get(index)
                .copied()
                .unwrap_or(1.0);
            encoded.push(
                self.resolve_vibe(reference, information, request.model)
                    .await?,
            );
        }
        request.references = encoded;
        request.reference_information.clear();
        Ok(request)
    }
    async fn resolve_vibe(
        &self,
        value: &str,
        information: f64,
        model: Model,
    ) -> Result<String, Error> {
        match vibe_input(value) {
            VibeInput::Token(token) => Ok(token.to_owned()),
            VibeInput::Image(image) => self.encode_vibe_wire(image, information, model).await,
        }
    }
}

enum VibeInput<'a> {
    Image(&'a str),
    Token(&'a str),
}

fn vibe_input(value: &str) -> VibeInput<'_> {
    if let Some(token) = value.strip_prefix("token:") {
        return VibeInput::Token(token);
    }
    if let Some(image) = value.strip_prefix("image:") {
        return VibeInput::Image(image);
    }
    // Existing callers may supply raw PNG/JPEG bytes as standard base64.
    // Decode only the signature, never the entire (potentially large) input.
    let prefix = value
        .get(..12)
        .and_then(|s| base64::engine::general_purpose::STANDARD.decode(s).ok());
    if value.starts_with("/9j/") || prefix.is_some_and(|p| p.starts_with(b"\x89PNG\r\n\x1a\n")) {
        VibeInput::Image(value)
    } else {
        VibeInput::Token(value)
    }
}

fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    bytes
        .iter()
        .fold(String::with_capacity(bytes.len() * 2), |mut out, b| {
            let _ = write!(out, "{b:02x}");
            out
        })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn vibe_token_and_raw_inputs_are_explicitly_distinguishable() {
        let raw = base64::engine::general_purpose::STANDARD.encode(crate::imaging::TINY_PNG);
        assert!(matches!(vibe_input(&raw), VibeInput::Image(s) if s == raw));
        assert!(matches!(vibe_input(&format!("token:{raw}")), VibeInput::Token(s) if s == raw));
        assert!(matches!(vibe_input("image:cmVm"), VibeInput::Image("cmVm")));
        assert!(matches!(vibe_input("cmVm"), VibeInput::Token("cmVm")));
    }
}
