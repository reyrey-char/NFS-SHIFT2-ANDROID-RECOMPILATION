#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NDK_VERSION="27.2.12479018"

if [[ -z "${ANDROID_NDK_HOME:-}" ]]; then
  if [[ -z "${ANDROID_HOME:-}" ]]; then
    echo "Set ANDROID_NDK_HOME or ANDROID_HOME before building the Android Go decoder." >&2
    exit 1
  fi
  ANDROID_NDK_HOME="$ANDROID_HOME/ndk/$NDK_VERSION"
fi

case "$(uname -s)" in
  Linux) HOST_TAG="linux-x86_64" ;;
  Darwin)
    if [[ "$(uname -m)" == "arm64" ]]; then
      HOST_TAG="darwin-arm64"
    else
      HOST_TAG="darwin-x86_64"
    fi
    ;;
  *)
    echo "Unsupported build host: $(uname -s). Use Linux or macOS with Android NDK $NDK_VERSION." >&2
    exit 1
    ;;
esac

TOOLCHAIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/$HOST_TAG/bin"
CC="$TOOLCHAIN/aarch64-linux-android24-clang"
if [[ ! -x "$CC" ]]; then
  echo "Android ARM64 compiler not found: $CC" >&2
  exit 1
fi
if ! command -v go >/dev/null 2>&1; then
  echo "Go 1.26.12 or newer is required." >&2
  exit 1
fi

BUILD_DIR="$ROOT/build/android-xmem"
JNI_DIR="$ROOT/app/src/main/jniLibs/arm64-v8a"
mkdir -p "$BUILD_DIR" "$JNI_DIR"

(
  cd "$ROOT/tools/xmemlzx"
  GOOS=android GOARCH=arm64 GOARM64=v8.0 CGO_ENABLED=1 CC="$CC" \
    go build -buildmode=c-shared -trimpath -buildvcs=false \
      -ldflags="-s -w -extldflags=-Wl,-soname,libxmemlzx.so" \
      -o "$BUILD_DIR/libxmemlzx.so" .
)

cp "$BUILD_DIR/libxmemlzx.so" "$JNI_DIR/libxmemlzx.so"
file "$JNI_DIR/libxmemlzx.so"
READ_ELF="$TOOLCHAIN/llvm-readelf"
if [[ ! -x "$READ_ELF" ]]; then
  READ_ELF="readelf"
fi
"$READ_ELF" -h "$JNI_DIR/libxmemlzx.so" > "$BUILD_DIR/libxmemlzx-header.txt"
grep -q "ELF64" "$BUILD_DIR/libxmemlzx-header.txt"
grep -q "AArch64" "$BUILD_DIR/libxmemlzx-header.txt"
"$READ_ELF" -d "$JNI_DIR/libxmemlzx.so" > "$BUILD_DIR/libxmemlzx-dynamic.txt"
grep -q "SONAME.*libxmemlzx.so" "$BUILD_DIR/libxmemlzx-dynamic.txt"
echo "Built Android ARM64 Go XMem decoder: $JNI_DIR/libxmemlzx.so"
