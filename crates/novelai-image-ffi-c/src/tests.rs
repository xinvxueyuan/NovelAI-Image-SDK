//! Exercise the C ABI the way a foreign caller does: through the exported
//! functions, not the Rust helpers.

use std::ffi::CString;
use std::ptr;

use crate::{NaiBuffer, NaiClient, nai_buffer_free, nai_call, nai_client_free, nai_client_new};

fn call(client: *const NaiClient, method: &str, payload: Option<&str>) -> serde_json::Value {
    let method = CString::new(method).unwrap();
    let payload = payload.map(|text| CString::new(text).unwrap());
    let payload_ptr = payload.as_ref().map_or(ptr::null(), |value| value.as_ptr());
    let mut buffer = NaiBuffer {
        data: ptr::null_mut(),
        len: 0,
        cap: 0,
    };
    let status = unsafe { nai_call(client, method.as_ptr(), payload_ptr, &mut buffer) };
    assert_eq!(status, 0);
    let bytes = unsafe { std::slice::from_raw_parts(buffer.data, buffer.len) };
    let value = serde_json::from_slice(bytes).expect("envelope is JSON");
    unsafe { nai_buffer_free(&mut buffer) };
    value
}

fn new_client(payload: &str) -> (Option<*mut NaiClient>, serde_json::Value) {
    let payload = CString::new(payload).unwrap();
    let mut error = NaiBuffer {
        data: ptr::null_mut(),
        len: 0,
        cap: 0,
    };
    let client = unsafe { nai_client_new(payload.as_ptr(), &mut error) };
    if client.is_null() {
        let bytes = unsafe { std::slice::from_raw_parts(error.data, error.len) };
        let value = serde_json::from_slice(bytes).expect("envelope is JSON");
        unsafe { nai_buffer_free(&mut error) };
        (None, value)
    } else {
        (Some(client), serde_json::Value::Null)
    }
}

#[test]
fn stateless_calls_work_without_a_client() {
    let version = call(ptr::null(), "version", None);
    assert_eq!(version["ok"], true);
    assert_eq!(version["value"], env!("CARGO_PKG_VERSION"));

    let models = call(ptr::null(), "list_models", None);
    assert_eq!(models["ok"], true);
    assert_eq!(models["value"].as_array().unwrap().len(), 15);

    let explanation = call(ptr::null(), "error_explanation", Some(r#"{"code":401}"#));
    assert_eq!(
        explanation["value"],
        "authentication failed (missing, invalid, or expired credentials)"
    );

    let key = call(
        ptr::null(),
        "derive_access_key",
        Some(r#"{"username":"user","password":"pass"}"#),
    );
    assert_eq!(key["ok"], true);
    assert_eq!(key["value"].as_str().unwrap().len(), 64);

    let headers = call(ptr::null(), "browser_headers", None);
    assert_eq!(headers["ok"], true);
    assert!(headers["value"]["User-Agent"].is_string());
}

#[test]
fn unknown_methods_and_missing_clients_are_errors() {
    let unknown = call(ptr::null(), "nope", None);
    assert_eq!(unknown["ok"], false);
    assert_eq!(unknown["error"]["kind"], "validation");

    let no_client = call(ptr::null(), "generate", Some(r#"{"prompt":"x"}"#));
    assert_eq!(no_client["ok"], false);
    assert!(
        no_client["error"]["reason"]
            .as_str()
            .unwrap()
            .contains("nai_client_new")
    );
}

#[test]
fn a_client_validates_requests_without_network_access() {
    let token = "a".repeat(64);
    let payload = format!(r#"{{"credentials":{{"token":"{token}"}}}}"#);
    let (client, error) = new_client(&payload);
    assert!(error.is_null());
    let client = client.expect("client");

    let estimate = call(
        client,
        "estimate_anlas_cost",
        Some(r#"{"request":{"prompt":"1girl","width":832,"height":1216,"steps":28}}"#),
    );
    assert_eq!(estimate["ok"], true, "{estimate}");
    assert!(estimate["value"]["anlas"].as_u64().unwrap() > 0);

    let invalid = call(
        client,
        "estimate_anlas_cost",
        Some(r#"{"request":{"prompt":""}}"#),
    );
    assert_eq!(invalid["ok"], false);
    assert_eq!(invalid["error"]["kind"], "validation");

    unsafe { nai_client_free(client) };
}

#[test]
fn a_bad_client_payload_reports_an_error_envelope() {
    let (client, error) = new_client(r#"{"credentials":{"token":""}}"#);
    assert!(client.is_none());
    assert_eq!(error["ok"], false);
    assert_eq!(error["error"]["kind"], "validation");

    let (client, error) = new_client("not json");
    assert!(client.is_none());
    assert_eq!(error["error"]["kind"], "validation");
}

#[test]
fn omitted_error_buffer_never_takes_ownership() {
    // The absent C output must not even build its buffer.
    unsafe { crate::write_buffer(ptr::null_mut(), || panic!("unused output")) };
    let invalid = CString::new("not json").unwrap();
    assert!(unsafe { nai_client_new(invalid.as_ptr(), ptr::null_mut()) }.is_null());
}

#[test]
fn zero_event_limit_never_sends_a_request() {
    let (client, _) = new_client(
        r#"{"credentials":{"token":"test"},"options":{"image_base_url":"http://127.0.0.1:1"}}"#,
    );
    let client = client.expect("client");
    let result = call(
        client,
        "collect_generation",
        Some(r#"{"request":{"prompt":"test"},"max_events":0}"#),
    );
    unsafe { nai_client_free(client) };
    assert_eq!(result, serde_json::json!({"ok": true, "value": []}));
}
