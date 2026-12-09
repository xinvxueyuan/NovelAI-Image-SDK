package novelai

import (
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"sync"
	"time"
	"unsafe"

	"github.com/ebitengine/purego"
)

const modulePath = "github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go"

//go:embed checksums.json
var checksumsFS embed.FS

// buffer mirrors `NaiBuffer` in crates/novelai-image-ffi-c/src/lib.rs.
type buffer struct {
	data *byte
	len  uintptr
	cap  uintptr
}

var (
	libraryLoader retryableLoader

	fnCall       func(client unsafe.Pointer, method *byte, payload *byte, out *buffer) int32
	fnNew        func(payload *byte, outError *buffer) unsafe.Pointer
	fnFreeClient func(client unsafe.Pointer)
	fnFreeBuffer func(value *buffer)
)

// retryableLoader publishes the result of one attempt to concurrent callers.
// Only a successful load is permanent; e.g. a temporary download failure can
// be retried without restarting the process.
type retryableLoader struct {
	mu      sync.Mutex
	loaded  bool
	attempt *loadAttempt
}

type loadAttempt struct {
	done chan struct{}
	err  error
}

func (l *retryableLoader) run(load func() error) error {
	l.mu.Lock()
	if l.loaded {
		l.mu.Unlock()
		return nil
	}
	if attempt := l.attempt; attempt != nil {
		l.mu.Unlock()
		<-attempt.done
		return attempt.err
	}
	attempt := &loadAttempt{done: make(chan struct{})}
	l.attempt = attempt
	l.mu.Unlock()

	err := load()
	l.mu.Lock()
	attempt.err = err
	l.loaded = err == nil
	l.attempt = nil
	close(attempt.done)
	l.mu.Unlock()
	return err
}

// Load opens the native library. It is called automatically by the first API
// call; call it explicitly to surface a load error early.
func Load() error {
	return libraryLoader.run(loadLibrary)
}

func loadLibrary() (err error) {
	path, err := ensureLibrary()
	if err != nil {
		return err
	}
	handle, err := openLibrary(path)
	if err != nil {
		return fmt.Errorf("novelai: opening %s: %w", path, err)
	}
	// purego reports missing exports as a panic. Do not publish a partial
	// registration, or pin a failed library and prevent correcting the path.
	defer func() {
		if failure := recover(); failure != nil {
			closeLibrary(handle)
			err = fmt.Errorf("novelai: binding %s: %v", path, failure)
		}
	}()
	var call func(unsafe.Pointer, *byte, *byte, *buffer) int32
	var newClient func(*byte, *buffer) unsafe.Pointer
	var freeClient func(unsafe.Pointer)
	var freeBuffer func(*buffer)
	purego.RegisterLibFunc(&call, handle, "nai_call")
	purego.RegisterLibFunc(&newClient, handle, "nai_client_new")
	purego.RegisterLibFunc(&freeClient, handle, "nai_client_free")
	purego.RegisterLibFunc(&freeBuffer, handle, "nai_buffer_free")
	fnCall, fnNew, fnFreeClient, fnFreeBuffer = call, newClient, freeClient, freeBuffer
	return nil
}

// LibraryPath reports the native library Load would use, resolving (and
// downloading) it if necessary.
func LibraryPath() (string, error) {
	return ensureLibrary()
}

func ensureLibrary() (string, error) {
	if explicit := os.Getenv("NOVELAI_SDK_LIBRARY"); explicit != "" {
		return explicit, nil
	}
	tag, name, err := platform()
	if err != nil {
		return "", err
	}
	version, err := moduleVersion()
	if err != nil {
		return "", err
	}
	cache, err := os.UserCacheDir()
	if err != nil {
		return "", fmt.Errorf("novelai: locating a cache directory: %w", err)
	}
	target := filepath.Join(cache, "novelai-image-sdk", version, tag, name)
	if _, err := os.Stat(target); err == nil {
		return target, nil
	}
	if os.Getenv("NOVELAI_SDK_NO_DOWNLOAD") == "1" {
		return "", fmt.Errorf(
			"novelai: %s is not cached and NOVELAI_SDK_NO_DOWNLOAD is set; "+
				"set NOVELAI_SDK_LIBRARY to a built library", target)
	}
	return download(version, tag, name, target)
}

func download(version, tag, name, target string) (string, error) {
	checksums, err := checksums()
	if err != nil {
		return "", err
	}
	expected, ok := checksums[tag]
	if !ok {
		return "", fmt.Errorf("novelai: release %s has no prebuilt library for %s", version, tag)
	}
	url := fmt.Sprintf(
		"https://github.com/xinvxueyuan/NovelAI-Image-SDK/releases/download/%s/novelai_image_sdk_c-%s",
		version, platformAsset(tag, name),
	)
	if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
		return "", fmt.Errorf("novelai: creating %s: %w", filepath.Dir(target), err)
	}
	client := &http.Client{Timeout: 5 * time.Minute}
	response, err := client.Get(url)
	if err != nil {
		return "", fmt.Errorf("novelai: downloading %s: %w", url, err)
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return "", fmt.Errorf("novelai: downloading %s: HTTP %d", url, response.StatusCode)
	}
	temporary, err := os.CreateTemp(filepath.Dir(target), ".download-*")
	if err != nil {
		return "", fmt.Errorf("novelai: creating a temporary file: %w", err)
	}
	defer os.Remove(temporary.Name())
	hash := sha256.New()
	if _, err := io.Copy(io.MultiWriter(temporary, hash), response.Body); err != nil {
		temporary.Close()
		return "", fmt.Errorf("novelai: writing %s: %w", target, err)
	}
	if err := temporary.Close(); err != nil {
		return "", fmt.Errorf("novelai: closing %s: %w", target, err)
	}
	actual := hex.EncodeToString(hash.Sum(nil))
	if actual != expected {
		return "", fmt.Errorf(
			"novelai: checksum mismatch for %s: expected %s, got %s", url, expected, actual)
	}
	if err := os.Rename(temporary.Name(), target); err != nil {
		return "", fmt.Errorf("novelai: installing %s: %w", target, err)
	}
	return target, nil
}

func checksums() (map[string]string, error) {
	data, err := checksumsFS.ReadFile("checksums.json")
	if err != nil {
		return nil, fmt.Errorf("novelai: reading embedded checksums: %w", err)
	}
	var values map[string]string
	if err := json.Unmarshal(data, &values); err != nil {
		return nil, fmt.Errorf("novelai: parsing embedded checksums: %w", err)
	}
	return values, nil
}

func platform() (tag, name string, err error) {
	return platformFor(runtime.GOOS, runtime.GOARCH)
}

func platformFor(goos, goarch string) (tag, name string, err error) {
	var arch string
	switch goarch {
	case "amd64":
		arch = "x64"
	case "arm64":
		arch = "arm64"
	default:
		return "", "", fmt.Errorf("novelai: unsupported platform %s/%s", goos, goarch)
	}
	switch goos {
	case "windows":
		if arch != "x64" {
			return "", "", fmt.Errorf("novelai: no Windows build for %s", arch)
		}
		return "win-x64", "novelai_image_sdk_c.dll", nil
	case "linux":
		return "linux-" + arch, "libnovelai_image_sdk_c.so", nil
	case "darwin":
		return "mac-" + arch, "libnovelai_image_sdk_c.dylib", nil
	default:
		return "", "", fmt.Errorf("novelai: unsupported platform %s/%s", goos, goarch)
	}
}

func platformAsset(tag, name string) string {
	return tag + filepath.Ext(name)
}

func moduleVersion() (string, error) {
	if value := os.Getenv("NOVELAI_SDK_VERSION"); value != "" {
		return value, nil
	}
	if info, ok := debug.ReadBuildInfo(); ok {
		for _, dependency := range info.Deps {
			if dependency.Path == modulePath && dependency.Version != "" {
				return dependency.Version, nil
			}
		}
		if info.Main.Path == modulePath && info.Main.Version != "(devel)" && info.Main.Version != "" {
			return info.Main.Version, nil
		}
	}
	return "", fmt.Errorf(
		"novelai: cannot determine the module version; set NOVELAI_SDK_VERSION " +
			"or NOVELAI_SDK_LIBRARY")
}

// cString returns a NUL-terminated copy of value and keeps it alive until the
// callback returns.
func cString[T any](value string, call func(*byte) T) T {
	bytes := append([]byte(value), 0)
	result := call(&bytes[0])
	runtime.KeepAlive(bytes)
	return result
}

func cStringPtr(value *string) (*byte, func()) {
	if value == nil {
		return nil, func() {}
	}
	bytes := append([]byte(*value), 0)
	return &bytes[0], func() { runtime.KeepAlive(bytes) }
}
