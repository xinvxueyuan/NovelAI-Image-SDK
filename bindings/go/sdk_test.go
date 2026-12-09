package novelai

import (
	"os"
	"strings"
	"sync"
	"testing"
)

func requireNative(t *testing.T) {
	t.Helper()
	if os.Getenv("NOVELAI_SDK_LIBRARY") == "" {
		t.Skip("set NOVELAI_SDK_LIBRARY to a built library")
	}
}

func TestStatelessCalls(t *testing.T) {
	requireNative(t)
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
	requireNative(t)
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
	requireNative(t)
	empty := ""
	if _, err := NewClient(Credentials{Token: &empty}, nil); err == nil {
		t.Fatal("expected an empty token to be rejected")
	}
}

func TestClientCloseLifecycle(t *testing.T) {
	requireNative(t)
	token := strings.Repeat("a", 64)
	client, err := NewClient(Credentials{Token: &token}, nil)
	if err != nil {
		t.Fatal(err)
	}
	also := *client
	req := GenerationRequest{Prompt: "test"}
	var wg sync.WaitGroup
	start := make(chan struct{})
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			<-start
			_, err := also.ResolveRequest(req)
			if err != nil && err.Error() != "novelai: client is closed" {
				t.Error(err)
			}
		}()
	}
	close(start)
	client.Close()
	wg.Wait()
	also.Close()
	if _, err := also.ResolveRequest(req); err == nil {
		t.Fatal("closed client accepted a call")
	}
}
