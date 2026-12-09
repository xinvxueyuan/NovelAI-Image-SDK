//! Public API regressions against local servers only.
use super::{client, err_stream, final_event, png_frame};
use novelai_image_sdk::{
    auth::Credentials, client::NovelAiClient, config::ClientConfig, constants::Model, error::Error,
    models::GenerationRequest,
};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use wiremock::{
    Mock, MockServer, ResponseTemplate,
    matchers::{body_partial_json, method, path},
};

#[tokio::test]
async fn an_estimate_cannot_perform_any_io() {
    let server = MockServer::start().await;
    let sdk = client(&server);
    let req = GenerationRequest::new("test")
        .estimate_only(true)
        .build()
        .unwrap();
    assert!(matches!(
        sdk.generate(&req).await,
        Err(Error::Validation { .. })
    ));
    assert!(matches!(
        err_stream(sdk.stream_generation(&req).await),
        Error::Validation { .. }
    ));
    assert_eq!(server.received_requests().await.unwrap().len(), 0);
}

#[tokio::test]
async fn encoded_vibe_is_portable_between_clients() {
    let server = MockServer::start().await;
    Mock::given(method("POST"))
        .and(path("/ai/encode-vibe"))
        .respond_with(ResponseTemplate::new(200).set_body_bytes(b"token"))
        .expect(1)
        .mount(&server)
        .await;
    let token = client(&server)
        .encode_vibe("image", 0.5, Model::V4_5)
        .await
        .unwrap();
    Mock::given(method("POST"))
        .and(path("/ai/generate-image-stream"))
        .and(body_partial_json(
            serde_json::json!({"parameters": {"reference_image_multiple": [token]}}),
        ))
        .respond_with(
            ResponseTemplate::new(200).set_body_bytes(png_frame(&[final_event(b"image")])),
        )
        .expect(1)
        .mount(&server)
        .await;
    let request = GenerationRequest::new("test")
        .references(vec![token])
        .build()
        .unwrap();
    assert_eq!(client(&server).generate(&request).await.unwrap().len(), 1);
}

#[tokio::test]
async fn ambiguous_provider_token_is_portable_but_never_reencoded() {
    use base64::Engine as _;
    let server = MockServer::start().await;
    // Treat benign image fixture bytes as opaque encoder output. A new SDK
    // instance must still forward the original bytes unchanged.
    let raw_token = base64::engine::general_purpose::STANDARD.encode(super::TINY_PNG);
    Mock::given(method("POST"))
        .and(path("/ai/encode-vibe"))
        .respond_with(ResponseTemplate::new(200).set_body_bytes(super::TINY_PNG))
        .expect(1)
        .mount(&server)
        .await;
    let token = client(&server)
        .encode_vibe("image", 0.5, Model::V4_5)
        .await
        .unwrap();
    assert_eq!(token, format!("token:{raw_token}"));
    Mock::given(method("POST"))
        .and(path("/ai/generate-image-stream"))
        .and(body_partial_json(
            serde_json::json!({"parameters":{"reference_image_multiple":[raw_token]}}),
        ))
        .respond_with(
            ResponseTemplate::new(200).set_body_bytes(png_frame(&[final_event(b"image")])),
        )
        .expect(1)
        .mount(&server)
        .await;
    let request = GenerationRequest::new("test")
        .references(vec![token])
        .build()
        .unwrap();
    assert_eq!(client(&server).generate(&request).await.unwrap().len(), 1);
}

#[tokio::test]
async fn v3_rejects_unsupported_references_before_io() {
    let server = MockServer::start().await;
    let req = GenerationRequest::new("test")
        .model(Model::V3)
        .references(vec!["token:opaque".into()])
        .build()
        .unwrap();
    assert!(matches!(
        client(&server).generate(&req).await,
        Err(Error::Validation { .. })
    ));
    assert_eq!(server.received_requests().await.unwrap().len(), 0);
}

#[tokio::test]
async fn raw_and_encoded_vibes_preserve_order_and_share_the_encoder_cache() {
    use base64::Engine as _;
    let raw = base64::engine::general_purpose::STANDARD.encode(super::TINY_PNG);
    let server = MockServer::start().await;
    Mock::given(method("POST"))
        .and(path("/ai/encode-vibe"))
        .and(body_partial_json(
            serde_json::json!({"image":raw,"information_extracted":0.5}),
        ))
        .respond_with(ResponseTemplate::new(200).set_body_bytes(b"new"))
        .expect(1)
        .mount(&server)
        .await;
    Mock::given(method("POST"))
        .and(path("/ai/generate-image-stream"))
        .and(body_partial_json(serde_json::json!({"parameters": {
            "reference_image_multiple": ["bmV3", "old", "bmV3"],
            "reference_strength_multiple":[0.3,0.5,0.7]
        }})))
        .respond_with(
            ResponseTemplate::new(200).set_body_bytes(png_frame(&[final_event(b"image")])),
        )
        .expect(1)
        .mount(&server)
        .await;
    let req = GenerationRequest::new("test")
        .references(vec![
            raw.clone(),
            "token:old".into(),
            format!("image:{raw}"),
        ])
        .reference_information(vec![0.5, 1.0, 0.5])
        .reference_strengths(vec![0.3, 0.5, 0.7])
        .build()
        .unwrap();
    assert_eq!(client(&server).generate(&req).await.unwrap().len(), 1);
}

async fn stalled_body(status: u16) -> (NovelAiClient, tokio::task::JoinHandle<()>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}", listener.local_addr().unwrap());
    let task = tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.unwrap();
        let mut buf = [0; 2048];
        let _ = socket.read(&mut buf).await.unwrap();
        let head = format!("HTTP/1.1 {status} response\r\nContent-Length: 12\r\n\r\na");
        socket.write_all(head.as_bytes()).await.unwrap();
        std::future::pending::<()>().await;
    });
    let mut config = ClientConfig::new(Credentials::token("test"))
        .with_image_base_url(url.clone())
        .with_account_base_url(url);
    config.timeout = Duration::from_millis(150);
    (NovelAiClient::new(config).unwrap(), task)
}

#[tokio::test]
async fn deadline_covers_unary_body_and_stream_error_body() {
    let request = GenerationRequest::new("test").build().unwrap();
    for status in [200, 401] {
        let (sdk, task) = stalled_body(status).await;
        let error =
            tokio::time::timeout(Duration::from_secs(3), await_stall(&sdk, &request, status))
                .await
                .expect("SDK did not enforce the body deadline");
        task.abort();
        assert!(matches!(error, Error::Timeout { .. }), "{error:?}");
    }
}

async fn await_stall(sdk: &NovelAiClient, request: &GenerationRequest, status: u16) -> Error {
    if status == 200 {
        sdk.generate(request).await.unwrap_err()
    } else {
        err_stream(sdk.stream_generation(request).await)
    }
}
