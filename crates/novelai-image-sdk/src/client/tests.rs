use super::*;

#[test]
fn upscale_rejects_non_4x_and_unsupported_models() {
    // The validation runs before any I/O, so a config-less client is fine.
    // (Credential validation requires a token.)
    let client = NovelAiClient::new(ClientConfig::new(crate::auth::Credentials::token("t")))
        .expect("client");
    let rt = tokio::runtime::Runtime::new().unwrap();
    rt.block_on(async {
        let err = client
            .upscale(crate::imaging::TINY_PNG, 2, None)
            .await
            .unwrap_err();
        assert!(err.to_string().contains("4x only"));
        let err = client
            .upscale(crate::imaging::TINY_PNG, 4, Some(Model::V4_5))
            .await
            .unwrap_err();
        assert!(err.to_string().contains("does not support standalone"));
    });
}

#[test]
fn client_model_defaults_are_resolved_before_validation() {
    use crate::{auth::Credentials, constants::Action, spec::GenerationRequestSpec};
    let mut config = ClientConfig::new(Credentials::token("test-only"));
    config.default_model = Model::V5_INPAINT;
    let client = NovelAiClient::new(config).unwrap();
    let spec = GenerationRequestSpec {
        prompt: "x".into(),
        action: Some(Action::INPAINT.as_wire().into()),
        image: Some("x".into()),
        mask: Some("x".into()),
        ..Default::default()
    };
    assert_eq!(
        client.resolve_request(spec).unwrap().model,
        Model::V5_INPAINT
    );
    let explicit = GenerationRequestSpec {
        prompt: "x".into(),
        model: Some(Model::V4_5.as_wire().into()),
        ..Default::default()
    };
    assert_eq!(client.resolve_request(explicit).unwrap().model, Model::V4_5);
    assert_eq!(
        client.generation_request("x").build().unwrap().model,
        Model::V5_INPAINT
    );
    assert_eq!(
        client
            .generation_request("x")
            .model(Model::V4_5)
            .build()
            .unwrap()
            .model,
        Model::V4_5
    );
}
