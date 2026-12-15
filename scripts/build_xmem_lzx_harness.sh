#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CC_BIN="${CC:-cc}"
LIBMSPACK_SRC="${LIBMSPACK_SRC:-}"
OUTPUT_BIN="${OUTPUT_BIN:-$ROOT_DIR/build/xmem_lzx_harness}"

if [[ -z "$LIBMSPACK_SRC" ]]; then
    echo "error: set LIBMSPACK_SRC to a separate libmspack source checkout" >&2
    echo "example: export LIBMSPACK_SRC=\"\$HOME/libmspack\"" >&2
    exit 2
fi

MSPACK_DIR="$LIBMSPACK_SRC/libmspack/mspack"
for required in lzx.h lzxd.c system.h readbits.h readhuff.h; do
    if [[ ! -f "$MSPACK_DIR/$required" ]]; then
        echo "error: missing $MSPACK_DIR/$required" >&2
        echo "LIBMSPACK_SRC must point to the libmspack repository root" >&2
        exit 2
    fi
done

if ! command -v "$CC_BIN" >/dev/null 2>&1; then
    echo "error: C compiler not found: $CC_BIN" >&2
    exit 2
fi

mkdir -p "$(dirname "$OUTPUT_BIN")"
"$CC_BIN" \
    -std=c11 -O2 -Wall -Wextra \
    -D_FILE_OFFSET_BITS=64 \
    -I"$MSPACK_DIR" \
    "$ROOT_DIR/scripts/xmem_lzx_harness.c" \
    "$MSPACK_DIR/lzxd.c" \
    -o "$OUTPUT_BIN"

echo "built: $OUTPUT_BIN"
if git -C "$LIBMSPACK_SRC" rev-parse --short HEAD >/dev/null 2>&1; then
    echo "libmspack_source_commit=$(git -C "$LIBMSPACK_SRC" rev-parse --short HEAD)"
fi
echo "note: libmspack is an external LGPL-2.1 dependency; no third-party source was copied into this repository."
