package novelai

import (
	"errors"
	"sync"
	"sync/atomic"
	"testing"
)

func TestReleasePlatforms(t *testing.T) {
	digests, err := checksums()
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct{ os, arch, tag, name, asset string }{
		{"windows", "amd64", "win-x64", "novelai_image_sdk_c.dll", "win-x64.dll"},
		{"linux", "amd64", "linux-x64", "libnovelai_image_sdk_c.so", "linux-x64.so"},
		{"linux", "arm64", "linux-arm64", "libnovelai_image_sdk_c.so", "linux-arm64.so"},
		{"darwin", "amd64", "mac-x64", "libnovelai_image_sdk_c.dylib", "mac-x64.dylib"},
		{"darwin", "arm64", "mac-arm64", "libnovelai_image_sdk_c.dylib", "mac-arm64.dylib"},
	} {
		tag, name, err := platformFor(tc.os, tc.arch)
		if err != nil || tag != tc.tag || name != tc.name || platformAsset(tag, name) != tc.asset {
			t.Errorf("%s/%s: got %q %q %v", tc.os, tc.arch, tag, name, err)
		}
		if len(digests[tag]) != 64 {
			t.Errorf("missing SHA-256 for %s", tag)
		}
	}
	if _, _, err := platformFor("windows", "arm64"); err == nil {
		t.Error("unexpected prebuilt Windows ARM64")
	}
}

func TestLoadRetriesAndSharesSuccess(t *testing.T) {
	var l retryableLoader
	transient := errors.New("temporary failure")
	if err := l.run(func() error { return transient }); !errors.Is(err, transient) {
		t.Fatalf("first load: %v", err)
	}
	var count atomic.Int32
	var wg sync.WaitGroup
	for i := 0; i < 16; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if err := l.run(func() error { count.Add(1); return nil }); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if got := count.Load(); got != 1 {
		t.Errorf("%d successful initializations, want 1", got)
	}
}
