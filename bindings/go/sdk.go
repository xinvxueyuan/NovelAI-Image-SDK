package novelai

import (
	"encoding/json"
	"fmt"
	"unsafe"
)

// Error is a failure reported by the SDK.
type Error struct {
	// Kind is one of validation, authentication, missing-token,
	// insufficient-credits, concurrency, provider, timeout, transport,
	// response, image, config or internal.
	Kind string `json:"kind"`
	// Reason is the formatted message, including NovelAI's
	// ` [code X: explanation]` suffix when the provider supplied one.
	Reason string `json:"reason"`
	// Code is NovelAI's error code when known.
	Code *string `json:"code,omitempty"`
	// Explanation is NovelAI's documented explanation for Code.
	Explanation *string `json:"explanation,omitempty"`
	// Status is the HTTP status when the failure came from a response.
	Status *uint16 `json:"status,omitempty"`
}

func (e *Error) Error() string { return e.Reason }

type envelope struct {
	OK    bool            `json:"ok"`
	Value json.RawMessage `json:"value"`
	Error *Error          `json:"error"`
}

func callRaw(client unsafe.Pointer, method string, payload any) (json.RawMessage, error) {
	if err := Load(); err != nil {
		return nil, err
	}
	encoded, err := encode(payload)
	if err != nil {
		return nil, err
	}
	payloadPtr, release := cStringPtr(encoded)
	defer release()
	var value buffer
	status := cString(method, func(methodPtr *byte) int32 {
		return fnCall(client, methodPtr, payloadPtr, &value)
	})
	if status != 0 {
		return nil, fmt.Errorf("novelai: nai_call returned %d", status)
	}
	if value.data == nil || value.len == 0 {
		return nil, fmt.Errorf("novelai: the native library returned an empty response")
	}
	bytes := unsafe.Slice(value.data, int(value.len))
	result := make([]byte, len(bytes))
	copy(result, bytes)
	fnFreeBuffer(&value)

	var decoded envelope
	if err := json.Unmarshal(result, &decoded); err != nil {
		return nil, fmt.Errorf("novelai: decoding the response envelope: %w", err)
	}
	if !decoded.OK {
		if decoded.Error == nil {
			return nil, fmt.Errorf("novelai: the native library reported an error without details")
		}
		return nil, decoded.Error
	}
	return decoded.Value, nil
}

func call(client unsafe.Pointer, method string, payload any, target any) error {
	raw, err := callRaw(client, method, payload)
	if err != nil {
		return err
	}
	if target == nil {
		return nil
	}
	if err := json.Unmarshal(raw, target); err != nil {
		return fmt.Errorf("novelai: decoding %s: %w", method, err)
	}
	return nil
}

func encode(payload any) (*string, error) {
	if payload == nil {
		return nil, nil
	}
	if text, ok := payload.(string); ok {
		return &text, nil
	}
	bytes, err := json.Marshal(payload)
	if err != nil {
		return nil, fmt.Errorf("novelai: encoding the request: %w", err)
	}
	text := string(bytes)
	return &text, nil
}

// Version reports the SDK version.
func Version() (string, error) {
	var value string
	return value, call(nil, "version", nil, &value)
}

// ListModels returns the model catalog.
func ListModels() ([]ModelInfo, error) {
	var value []ModelInfo
	return value, call(nil, "list_models", nil, &value)
}

// ErrorExplanation returns NovelAI's explanation for a documented HTTP code.
func ErrorExplanation(code uint16) (string, bool, error) {
	var value *string
	if err := call(nil, "error_explanation", map[string]any{"code": code}, &value); err != nil {
		return "", false, err
	}
	if value == nil {
		return "", false, nil
	}
	return *value, true, nil
}

// DeriveAccessKey derives the 64-character login key from a password.
func DeriveAccessKey(username, password string) (string, error) {
	var value string
	err := call(nil, "derive_access_key", map[string]string{
		"username": username,
		"password": password,
	}, &value)
	return value, err
}

// BrowserHeaders returns the Chrome header block every request carries.
func BrowserHeaders() (map[string]string, error) {
	var value map[string]string
	return value, call(nil, "browser_headers", nil, &value)
}
