#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
# SPDX-License-Identifier: MIT
# Host: a native Actions runner (no cross-compilation). Only compiler steps run
# inside manylinux; checkout/setup-node/upload actions use their host Node runtime.
set -euo pipefail
kind=${1:?node, kotlin or c}
case ${2:?target} in
  linux-x64|x86_64-unknown-linux-gnu) arch=x86_64; tag=linux-x64 ;;
  linux-arm64|aarch64-unknown-linux-gnu) arch=aarch64; tag=linux-arm64 ;;
  *) echo "Unsupported Linux target: $2" >&2; exit 1 ;;
esac
test "$(uname -m)" = "$arch"
base="quay.io/pypa/manylinux_2_28_${arch}"
if [[ ${3:-} != inside ]]; then
  # Resolve the image once; the clean load test must use the same base even
  # if the registry moves its tag while we compile.
  docker pull "$base"
  image=$(docker image inspect --format '{{.Id}}' "$base")
  out=$(mktemp -d)
  mounts=(-v "$out:/out" -v "$PWD/scripts:/checks:ro")
  if [[ $kind == node ]]; then
    # setup-node installs the official Node 22 binary (glibc 2.28). Never
    # bind /usr/lib or a newer runner toolchain into the build environment.
    node_root=$(dirname "$(dirname "$(command -v node)")")
    mounts+=(-v "$node_root:/opt/release-node:ro")
  fi
  # Export just the selected commit, not the host's target/ or Cargo cache.
  git archive HEAD | docker run -i --rm "${mounts[@]}" "$image" \
    bash /checks/build_linux_native.sh "$kind" "$tag" inside
  version=$(python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml","rb"))["workspace"]["package"]["version"])')
  docker run --rm --network=none "${mounts[@]}" "$image" bash -euc '
    test "$(getconf GNU_LIBC_VERSION)" = "glibc 2.28"
    unset LD_LIBRARY_PATH LD_PRELOAD
    export LD_BIND_NOW=1
    case "$1" in
      node) /opt/release-node/bin/node -e "if (require(process.argv[1]).version() !== process.argv[2]) process.exit(1)" /out/*.node "$2" ;;
      c|kotlin) /opt/python/cp313-cp313/bin/python /checks/smoke_linux_native.py "$1" /out/*.so "$2" ;;
    esac' _ "$kind" "$version"
  case $kind in
    node) cp "$out"/*.node "$out/index.d.ts" bindings/node/ ;;
    kotlin)
      path="bindings/kotlin/src/main/resources/$tag"
      mkdir -p "$path"; cp "$out"/*.so "$path/"
      if [[ $tag == linux-x64 ]]; then cp -r "$out/generated" bindings/kotlin/; fi ;;
    c) mkdir -p dist; cp "$out"/*.so dist/ ;;
  esac
  exit 0
fi

# Nothing from the runner toolchain/OS participates in the link.
test "$(getconf GNU_LIBC_VERSION)" = "glibc 2.28"
mkdir /build; cd /build; tar xf -
py=/opt/python/cp313-cp313/bin/python
export RUSTUP_TOOLCHAIN
RUSTUP_TOOLCHAIN=$("$py" -c 'import tomllib; print(tomllib.load(open("rust-toolchain.toml","rb"))["toolchain"]["channel"])')
dnf install -y clang clang-devel cmake nasm perl-core zlib-devel
curl --proto '=https' --tlsv1.2 -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain "$RUSTUP_TOOLCHAIN"
export PATH="/root/.cargo/bin:$PATH"
case $kind in
  node)
    export PATH="/opt/release-node/bin:$PATH"
    node -e 'if (process.versions.node.split(".")[0] !== "22") process.exit(1)'
    cd bindings/node
    npm install --no-save @napi-rs/cli@3
    npx --no-install napi build --release --platform --manifest-path ../../crates/novelai-image-ffi-napi/Cargo.toml --output-dir . --target "$arch-unknown-linux-gnu"
    binary="novelai_image_ffi_napi.${tag}-gnu.node"
    cp "$binary" index.d.ts /out/ ;;
  kotlin)
    binary=libnovelai_image_sdk_ffi.so
    if [[ $tag == linux-x64 ]]; then
      cargo run --locked -p xtask -- bindings --language kotlin --release
      cp -r bindings/kotlin/generated /out/generated
    else
      cargo build --locked -p novelai-image-ffi-uniffi --release
    fi
    cp "target/release/$binary" /out/ ;;
  c)
    binary=libnovelai_image_sdk_c.so
    cargo build --locked -p novelai-image-ffi-c --release
    cp "target/release/$binary" /out/ ;;
  *) echo "unknown producer: $kind" >&2; exit 1 ;;
esac
"$py" /checks/check_linux_elf.py "$arch" "/out/$binary"
