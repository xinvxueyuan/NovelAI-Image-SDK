package novelai

import (
	"fmt"
	"sync"
	"unsafe"
)

// Client is a NovelAI client. It is safe for concurrent use.
type Client struct {
	state *clientState
}

// Copies of a Client share the same lifetime and synchronization.
type clientState struct {
	mu     sync.RWMutex
	handle unsafe.Pointer
}

// NewClient builds a client and validates the credential shape.
func NewClient(credentials Credentials, options *Options) (*Client, error) {
	if err := Load(); err != nil {
		return nil, err
	}
	payload := map[string]any{"credentials": credentials}
	if options != nil {
		payload["options"] = options
	}
	encoded, err := encode(payload)
	if err != nil {
		return nil, err
	}
	if encoded == nil {
		return nil, fmt.Errorf("novelai: credentials are required")
	}
	return newClient(*encoded)
}

func newClient(encoded string) (*Client, error) {
	var outError buffer
	bytes := append([]byte(encoded), 0)
	handle := fnNew(&bytes[0], &outError)
	runtimeKeepAlive(bytes)
	if handle == nil {
		if outError.data == nil {
			return nil, fmt.Errorf("novelai: the native library rejected the client without details")
		}
		err := decodeError(&outError)
		return nil, err
	}
	return &Client{state: &clientState{handle: handle}}, nil
}

// Close releases the native handle.
func (c *Client) Close() {
	if c == nil || c.state == nil {
		return
	}
	s := c.state
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.handle != nil {
		fnFreeClient(s.handle)
		s.handle = nil
	}
}

func (c *Client) call(method string, payload, target any) error {
	if c == nil || c.state == nil {
		return fmt.Errorf("novelai: client is closed")
	}
	s := c.state
	s.mu.RLock()
	defer s.mu.RUnlock()
	if s.handle == nil {
		return fmt.Errorf("novelai: client is closed")
	}
	return call(s.handle, method, payload, target)
}

// Generate creates images.
func (c *Client) Generate(request GenerationRequest) ([]Image, error) {
	var images []Image
	return images, c.call("generate", request, &images)
}

// CollectGeneration drains a V4+ / V5 stream into a list.
func (c *Client) CollectGeneration(request GenerationRequest, maxEvents *uint32) ([]GenerationEvent, error) {
	var events []GenerationEvent
	payload := map[string]any{"request": request}
	if maxEvents != nil {
		payload["max_events"] = *maxEvents
	}
	return events, c.call("collect_generation", payload, &events)
}

// ResolveRequest validates a request and returns the wire payload.
func (c *Client) ResolveRequest(request GenerationRequest) (ResolvedRequest, error) {
	var resolved ResolvedRequest
	return resolved, c.call("resolve_request", request, &resolved)
}

// EstimateAnlasCost prices a request without sending it.
func (c *Client) EstimateAnlasCost(request GenerationRequest, opus bool) (uint32, error) {
	var value struct {
		Anlas uint32 `json:"anlas"`
	}
	err := c.call("estimate_anlas_cost", map[string]any{
		"request": request,
		"opus":    opus,
	}, &value)
	return value.Anlas, err
}

// EncodeVibe turns a reference image into a vibe token.
func (c *Client) EncodeVibe(reference string, informationExtracted float64, model *string) (string, error) {
	var value string
	payload := map[string]any{
		"reference":             reference,
		"information_extracted": informationExtracted,
	}
	if model != nil {
		payload["model"] = *model
	}
	return value, c.call("encode_vibe", payload, &value)
}

// Upscale enlarges an image (V5 only, 4x).
func (c *Client) Upscale(imageBase64 string, factor uint32, model *string) (Image, error) {
	var value Image
	payload := map[string]any{"image_base64": imageBase64, "factor": factor}
	if model != nil {
		payload["model"] = *model
	}
	return value, c.call("upscale", payload, &value)
}

// Annotate runs a ControlNet annotator over an image.
func (c *Client) Annotate(imageBase64, model string) (Image, error) {
	var value Image
	return value, c.call("annotate", map[string]any{
		"image_base64": imageBase64,
		"model":        model,
	}, &value)
}

// Director runs one Director tool.
func (c *Client) Director(tool, imageBase64, prompt string, defry uint32, emotion *string, emotionLevel uint8) (Image, error) {
	var value Image
	payload := map[string]any{
		"tool":          tool,
		"image_base64":  imageBase64,
		"prompt":        prompt,
		"defry":         defry,
		"emotion_level": emotionLevel,
	}
	if emotion != nil {
		payload["emotion"] = *emotion
	}
	return value, c.call("director", payload, &value)
}

// SuggestTags asks the tagger for completing tags.
func (c *Client) SuggestTags(prompt string, model, language *string) ([]TagSuggestion, error) {
	var tags []TagSuggestion
	payload := map[string]any{"prompt": prompt}
	if model != nil {
		payload["model"] = *model
	}
	if language != nil {
		payload["language"] = *language
	}
	return tags, c.call("suggest_tags", payload, &tags)
}

// Subscription returns the account subscription record.
func (c *Client) Subscription() (map[string]any, error) {
	var value map[string]any
	return value, c.call("get_subscription", nil, &value)
}

// UserData returns the account user-data record.
func (c *Client) UserData() (map[string]any, error) {
	var value map[string]any
	return value, c.call("get_user_data", nil, &value)
}
