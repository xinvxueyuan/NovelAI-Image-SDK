# novelai-image-sdk for Go

```bash
go get github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go@latest
```

```go
package main

import (
	"fmt"

	novelai "github.com/xinvxueyuan/NovelAI-Image-SDK/bindings/go"
)

func main() {
	token := "pst-..."
	client, err := novelai.NewClient(novelai.Credentials{Token: &token}, nil)
	if err != nil {
		panic(err)
	}
	defer client.Close()

	images, err := client.Generate(novelai.GenerationRequest{
		Prompt: "1girl, cinematic lighting",
	})
	if err != nil {
		panic(err)
	}
	for _, image := range images {
		fmt.Println(image.Filename, len(image.DataBase64))
	}
}
```

The package uses [`purego`](https://github.com/ebitengine/purego), so `cgo` and
a C toolchain are not required and `GOOS`/`GOARCH` cross-compilation works as
usual.

## The native library

The first call downloads `novelai_image_sdk_c-<platform>` from the matching
GitHub release and caches it under `os.UserCacheDir()`; the download is checked
against the SHA-256 committed in `checksums.json`. Point at a locally built
library instead with:

```bash
cargo build -p novelai-image-ffi-c --release
export NOVELAI_SDK_LIBRARY="$PWD/target/release/libnovelai_image_sdk_c.so"
```

`NOVELAI_SDK_VERSION` overrides the version used for the download, and
`NOVELAI_SDK_NO_DOWNLOAD=1` makes a missing cache entry an error.

## Requests

`GenerationRequest` mirrors the 45-field host request used by every binding.
Fields left unset take the documented defaults, and the same validation runs
locally before anything is sent, so `EstimateAnlasCost` works offline.

`Error` carries `Kind`, `Reason` (including NovelAI's
` [code X: explanation]` suffix) and the provider's `Code`/`Status`.
