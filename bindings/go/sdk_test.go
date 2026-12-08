package novelai

import (
	"os"
	"strings"
	"testing"
)

func TestMain(m *testing.M) {
	if os.Getenv("NOVELAI_SDK_LIBRARY") == "" {
		// Tests need a built library; CI sets this to the artifact it built.
		os.Exit(0)
	}
	os.Exit(m.Run())
}

func TestStatelessCalls(t *testing.T) {
	version, err := Version()
	if err != nil {
		t.Fatal(err)
	}
	if version == "" {
		t.Fatal("empty version")
	}

	models, err := ListModels()
	if err != nil {
		t.Fatal(err)
	}
	if len(models) != 15 {
		t.Fatalf("expected 15 models, got %d", len(models))
	}
	if models[0].ID == "" || len(models[0].UCPresets) == 0 {
		t.Fatalf("model catalog is incomplete: %+v", models[0])
	}

	explanation, ok, err := ErrorExplanation(401)
	if err != nil || !ok {
		t.Fatalf("explanation: %v %v", ok, err)
	}
	if !strings.Contains(explanation, "authentication") {
		t.Fatalf("unexpected explanation: %q", explanation)
	}

	key, err := DeriveAccessKey("user", "pass")
	if err != nil {
		t.Fatal(err)
	}
	if len(key) != 64 {
		t.Fatalf("expected a 64-character key, got %d", len(key))
	}

	headers, err := BrowserHeaders()
	if err != nil {
		t.Fatal(err)
	}
	if headers["User-Agent"] == "" {
		t.Fatalf("missing User-Agent: %+v", headers)
	}
}

func TestClientValidatesRequests(t *testing.T) {
	token := strings.Repeat("a", 64)
	client, err := NewClient(Credentials{Token: &token}, nil)
	if err != nil {
		t.Fatal(err)
	}
	defer client.Close()

	width := uint32(832)
	height := uint32(1216)
	anlas, err := client.EstimateAnlasCost(GenerationRequest{
		Prompt: "1girl",
		Width:  &width,
		Height: &height,
	}, false)
	if err != nil {
		t.Fatal(err)
	}
	if anlas == 0 {
		t.Fatal("expected a non-zero estimate")
	}

	_, err = client.EstimateAnlasCost(GenerationRequest{Prompt: ""}, false)
	if err == nil {
		t.Fatal("expected validation to reject an empty prompt")
	}
	var failure *Error
	if !asError(err, &failure) || failure.Kind != "validation" {
		t.Fatalf("unexpected error: %v", err)
	}

	resolved, err := client.ResolveRequest(GenerationRequest{Prompt: "1girl", Width: &width, Height: &height})
	if err != nil {
		t.Fatal(err)
	}
	if resolved.Width != 832 || resolved.EffectivePrompt == "" {
		t.Fatalf("unexpected resolved request: %+v", resolved)
	}
}

func TestBadCredentialsAreReported(t *testing.T) {
	empty := ""
	if _, err := NewClient(Credentials{Token: &empty}, nil); err == nil {
		t.Fatal("expected an empty token to be rejected")
	}
}
