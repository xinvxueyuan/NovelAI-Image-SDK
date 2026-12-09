//! Bounded HTTP bodies. Limits are chosen by the operation, not by upstream MIME.
use bytes::Bytes;
use futures_util::{Stream, StreamExt};
use std::time::Duration;

use super::{Error, transport_error};

const MAX_ERROR_BODY: usize = 64 * 1024;

/// Buffered binary image/MessagePack results may contain multiple outputs.
#[derive(Clone, Copy)]
pub(super) enum BodyKind {
    Json,
    Vibe,
    Media,
}

impl BodyKind {
    fn limit(self) -> usize {
        match self {
            Self::Json => 4 * 1024 * 1024,
            Self::Vibe => 32 * 1024 * 1024,
            Self::Media => 256 * 1024 * 1024,
        }
    }
}

fn oversized(limit: usize) -> Error {
    Error::response(format!(
        "NovelAI response body exceeds the {limit}-byte limit"
    ))
}

async fn success_body(
    mut stream: impl Stream<Item = Result<Bytes, wreq::Error>> + Unpin,
    limit: usize,
) -> Result<Vec<u8>, Error> {
    // Do not preallocate a size supplied by the server. Count decoded bytes even
    // when Content-Length is absent or describes a compressed representation.
    let mut bytes = Vec::new();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(transport_error)?;
        if chunk.len() > limit - bytes.len() {
            return Err(oversized(limit));
        }
        bytes.extend_from_slice(&chunk);
    }
    Ok(bytes)
}

pub(super) async fn receive(
    builder: wreq::RequestBuilder,
    timeout: Duration,
    kind: BodyKind,
) -> Result<Vec<u8>, Error> {
    let response = builder.send().await.map_err(transport_error)?;
    let status = response.status().as_u16();
    if status >= 400 {
        let diagnostic = error_body(response.bytes_stream(), timeout).await?;
        crate::response::check_status(status, &diagnostic)?;
        return Ok(diagnostic);
    }
    let limit = kind.limit();
    if response
        .content_length()
        .is_some_and(|length| length > limit as u64)
    {
        return Err(oversized(limit));
    }
    success_body(response.bytes_stream(), limit).await
}

pub(super) async fn error_body(
    mut body: impl Stream<Item = Result<Bytes, wreq::Error>> + Unpin,
    idle_timeout: Duration,
) -> Result<Vec<u8>, Error> {
    let mut collected = Vec::new();
    while collected.len() < MAX_ERROR_BODY {
        let next = tokio::time::timeout(idle_timeout, body.next())
            .await
            .map_err(|_| Error::Timeout {
                message: "NovelAI error response timed out".into(),
            })?;
        let Some(chunk) = next else { break };
        let chunk = chunk.map_err(transport_error)?;
        let length = (MAX_ERROR_BODY - collected.len()).min(chunk.len());
        collected.extend_from_slice(&chunk[..length]);
    }
    Ok(collected)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn pieces() -> impl Stream<Item = Result<Bytes, wreq::Error>> + Unpin {
        futures_util::stream::iter([
            Ok(Bytes::from_static(b"abc")),
            Ok(Bytes::from_static(b"def")),
        ])
    }

    #[tokio::test]
    async fn success_body_checks_the_actual_size_across_chunks() {
        assert_eq!(success_body(pieces(), 6).await.unwrap(), b"abcdef");
        assert!(matches!(
            success_body(pieces(), 5).await,
            Err(Error::Response { .. })
        ));
    }
    #[tokio::test]
    async fn collects_only_the_diagnostic_prefix() {
        let long = Bytes::from(vec![b'x'; MAX_ERROR_BODY + 10]);
        let body = futures_util::stream::iter([Ok(long)]);
        assert_eq!(
            error_body(body, Duration::from_secs(1))
                .await
                .unwrap()
                .len(),
            MAX_ERROR_BODY
        );
    }
}
