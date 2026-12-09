use super::*;

#[test]
fn models_and_functions_expose_the_catalog() {
    let models = list_models();
    assert_eq!(models.len(), 15);
    assert!(
        models
            .iter()
            .any(|m| m.id == "nai-diffusion-5-full" && m.is_v5)
    );
    assert_eq!(
        error_explanation(402).unwrap(),
        "active subscription or Anlas required"
    );
    assert_eq!(browser_headers().len(), 13);
    assert_eq!(version(), novelai_image_sdk::VERSION);
}

#[test]
fn request_resolution_matches_the_core() {
    let client = NovelAiClient::new(
        Credentials {
            token: Some("t".into()),
            username: None,
            password: None,
        },
        None,
    )
    .expect("client");
    let resolved = client
        .resolve_request(GenerationRequest {
            prompt: "1girl".into(),
            width: Some(100),
            ..Default::default()
        })
        .expect("resolve");
    assert_eq!(resolved.width, 128);
    assert!(resolved.effective_prompt.starts_with("1girl"));
    let payload: serde_json::Value = serde_json::from_str(&resolved.payload_json).unwrap();
    assert_eq!(payload["model"], "nai-diffusion-4-5-full");
}

#[test]
fn advanced_fields_reach_the_payload() {
    let client = NovelAiClient::new(
        Credentials {
            token: Some("t".into()),
            username: None,
            password: None,
        },
        None,
    )
    .expect("client");
    let resolved = client
        .resolve_request(GenerationRequest {
            prompt: "1girl".into(),
            smea: Some(true),
            smea_dynamic: Some(false),
            auto_smea: Some(true),
            prefer_brownian: Some(false),
            skip_cfg_above_sigma: Some(19),
            use_order: Some(false),
            character_prompts: Some(vec![CharacterPrompt {
                prompt: "boy".into(),
                negative_prompt: "glasses".into(),
                x: 0.25,
                y: 0.75,
                enabled: true,
            }]),
            ..Default::default()
        })
        .expect("resolve");
    let payload: serde_json::Value = serde_json::from_str(&resolved.payload_json).unwrap();
    let params = &payload["parameters"];
    assert_eq!(params["sm"], true);
    assert_eq!(params["sm_dyn"], false);
    assert_eq!(params["autoSmea"], true);
    assert_eq!(params["prefer_brownian"], false);
    assert_eq!(params["skip_cfg_above_sigma"], 19);
    assert_eq!(params["v4_prompt"]["use_order"], false);
    assert_eq!(params["characterPrompts"][0]["prompt"], "boy");
    assert_eq!(
        params["v4_negative_prompt"]["caption"]["char_captions"][0]["char_caption"],
        "glasses"
    );
}

#[test]
fn omitted_fields_keep_their_documented_defaults() {
    let client = NovelAiClient::new(
        Credentials {
            token: Some("t".into()),
            username: None,
            password: None,
        },
        None,
    )
    .expect("client");
    let resolved = client
        .resolve_request(GenerationRequest {
            prompt: "1girl".into(),
            ..Default::default()
        })
        .expect("resolve");
    let payload: serde_json::Value = serde_json::from_str(&resolved.payload_json).unwrap();
    let params = &payload["parameters"];
    assert_eq!(params["prefer_brownian"], true);
    assert_eq!(params["autoSmea"], false);
    assert_eq!(params["add_original_image"], true);
    assert_eq!(params["controlnet_strength"], 1.0);
    assert_eq!(params["v4_prompt"]["use_order"], true);
}

#[test]
fn errors_keep_preformatted_messages() {
    let err = SdkError::from(novelai_image_sdk::error::Error::Authentication {
        message: "NovelAI HTTP 401: Unauthorized".into(),
        code: Some(novelai_image_sdk::error::ErrorCode::Http(401)),
        explanation: Some("authentication failed".into()),
    });
    assert_eq!(
        err.to_string(),
        "NovelAI HTTP 401: Unauthorized [code 401: authentication failed]"
    );
    assert!(
        matches!(err, SdkError::Authentication { code: Some(ref code), explanation: Some(ref explanation), .. }
        if code == "401" && explanation == "authentication failed")
    );
    let provider = novelai_image_sdk::error::Error::Provider {
        message: "conflict".into(),
        status: Some(409),
        code: Some(novelai_image_sdk::error::ErrorCode::Api(
            "MODEL_BUSY".into(),
        )),
        explanation: None,
    };
    let display = provider.to_string();
    let err = SdkError::from(provider);
    assert_eq!(err.to_string(), display);
    assert!(
        matches!(err, SdkError::Provider { status: Some(409), code: Some(ref code), .. }
        if code == "MODEL_BUSY")
    );
}

#[test]
fn credentials_never_format_their_contents() {
    let secret = "private-test-sentinel";
    for token in [None, Some(secret.to_owned())] {
        let credentials = Credentials {
            token,
            username: Some(secret.to_owned()),
            password: Some(secret.to_owned()),
        };
        assert!(!format!("{credentials}").contains(secret));
        assert!(!format!("{credentials:?}").contains(secret));
    }
}

#[test]
fn optional_model_is_resolved_using_its_client() {
    let mut config = CoreConfig::new(novelai_image_sdk::auth::Credentials::token("test"));
    config.default_model = core::Model::V3;
    let client = NovelAiClientCore::new(config).unwrap();
    let input = GenerationRequest {
        prompt: "test".into(),
        ..Default::default()
    };
    assert_eq!(input.to_core(&client).unwrap().model, core::Model::V3);
    let explicit = GenerationRequest {
        model: Some(core::Model::V4_5.as_wire().into()),
        ..input
    };
    assert_eq!(explicit.to_core(&client).unwrap().model, core::Model::V4_5);
}
