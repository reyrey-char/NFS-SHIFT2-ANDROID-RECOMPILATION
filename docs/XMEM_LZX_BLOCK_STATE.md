# XMem/LZX block-state investigation

**Status:** an independent MIT-licensed chunk-decoder candidate is now wired into a diagnostic tool; validation against the two real BFF CRCs is still pending.

## Executive finding

The existing diagnostic harness preserves XMem compressed-payload read boundaries, but it still presents all payloads to libmspack as one continuous LZX bitstream. That is not equivalent to the per-XMem-block decoder lifecycle used by the NFS/Shift-family reference implementation inspected here.

The earlier exact-size / wrong-CRC result from the libmspack harness is explained by a confirmed lifecycle mismatch: it treated the entry as one continuous bitstream instead of starting a fresh bit-reader for each XMem block. The source-level lifecycle used by OpenAssetTools is now confirmed, and the go-lzx `ChunkDecoder` follows the same high-level boundary model. This removes one major uncertainty, but does **not** establish decoder compatibility; the two CRC values are confirmed as BFF index metadata, but their checksum scope and match against decoded output remain unverified.

## Evidence

### 1. BFF entries are raw XMem streams

The public Shift-family `nfsshift.bms` script classifies BFF entry type 2 as `XMemDecompress` and passes the compressed entry range and declared output size to that decoder. This is not the outer `XCOMPRESS_FILE_IDENTIFIER_LZXNATIVE` container format.

Reference: [nfsshift.bms](https://github.com/ermo/s2u_ucp/blob/master/nfsshift.bms).

The supplied BFF index inventory records CRC32 `6529a98d` for `audio\\cars\\cobra_427.fsb` (entry 97) and `cbcbbd42` for `tracks\\alpental\\alpental.sgb` (entry 1020). This confirms the values' provenance as BFF index metadata, but not their checksum scope. The inventory's `crc32` field alone does not establish that the value is calculated over decompressed bytes. The project must still compare against a known-good decoded output before treating either value as a verified output checksum.

### 2. XMem framing

The OpenAssetTools XMem decoder parses:
- short header: two-byte big-endian compressed size; output size is 0x8000;
- extended header: `FF`, two-byte big-endian output size, then two-byte big-endian compressed size;
- after an extended block's compressed payload, it skips a five-byte suffix.

It rejects zero-sized compressed/output blocks and verifies that both the payload and extended suffix fit in the remaining input.

Reference: [OpenAssetTools XMemDecompress.cpp](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/src/XMemCompress/XMemDecompress.cpp).

The supplied Alpental and Cobra samples each have one final extended block and five trailing zero bytes. The old harness interpreted the first two suffix bytes as a zero-length short-header terminator and left three bytes unconsumed. The new parser skips the complete suffix explicitly.

### 3. Decoder lifecycle

OpenAssetTools creates one LZX context for the XMem entry, then invokes its block decoder separately for every XMem block. Each invocation creates a fresh bit-reader while retaining the LZX context and its history/state.

References:
- [OpenAssetTools XMemDecompress.cpp](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/src/XMemCompress/XMemDecompress.cpp)
- [OpenAssetTools LZX implementation](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/thirdparty/lzx/lzx.c)

The previous libmspack harness called `lzxd_decompress()` once for the entire declared output. Its bit-reader carries residual bits across input refills. Preserving byte-read boundaries in the callback therefore did not create a new bitstream at each XMem boundary.

### 4. Source-level cross-check of the chunk boundary model

The reference implementation was checked beyond its XMem wrapper:

- In OpenAssetTools' `lzx_decompress()`, `INIT_BITSTREAM` initializes the function-local bit buffer and bit count at the start of every call. The LZX history window, repeated offsets, active block type/remaining length, Huffman tables, and other persistent fields live in `lzx_state` and survive the next call.
- `XMemDecompressContext::Process()` owns one `lzx_state` for the entry and calls `lzx_decompress()` once for each framed payload. It advances over the compressed payload and the five-byte extended suffix separately.
- In go-lzx v1.0.0, `ChunkDecoder.beginChunk()` resets the reusable bitstream to the current input chunk. The `decodeState` and `blockStream` remain on the decoder, preserving the LZX history and active block reader between calls.

These source details support the validator's chosen lifecycle: fresh bit-reader per XMem chunk, persistent LZX state across chunks. They do not prove every LZX semantic detail is identical. In particular, a real-stream CRC match is still required to validate compressed Huffman blocks, alignment, offset handling, and any stream-specific transform behavior.

References:
- [OpenAssetTools XMemDecompress.cpp](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/src/XMemCompress/XMemDecompress.cpp)
- [OpenAssetTools lzx.c](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/thirdparty/lzx/lzx.c)
- [go-lzx v1.0.0 chunkdecoder.go](https://github.com/kentalee/go-lzx/blob/v1.0.0/chunkdecoder.go)
- [go-lzx v1.0.0 block.go](https://github.com/kentalee/go-lzx/blob/v1.0.0/block.go)

### Intel E8 header check against the supplied samples

The two raw XMem files are available in the personal Library and were re-parsed locally without modifying them. In each file, the first XMem block uses the short two-byte header, so the LZX stream begins at byte offset 2. The first LZX 16-bit little-endian word is `1e20` for Alpental and `1120` for Cobra. LZX reads the most-significant bit of that word first; the optional Intel file-size flag is therefore zero in both samples.

This confirms that these two streams do not declare an Intel file size in the LZX stream header. Keeping `IntelE8Disabled` in the current validator configuration is consistent with the observed samples; toggling E8 is not a supported explanation for their CRC mismatch.

| Sample | First payload bytes | Intel file-size flag |
|---|---|---:|
| Alpental SGB | `1e20a96fb54c0050` | 0 |
| Cobra 427 FSB | `1120e7d1711b0030` | 0 |

This only rules out a declared Intel E8 transform for these samples. It does not validate the remaining LZX decoding semantics or replace the CRC acceptance test.

### 5. Independent decoder candidate

The project now has an offline validator under `tools/xmemlzx/`. It uses the published MIT module [kentalee/go-lzx v1.0.0](https://github.com/kentalee/go-lzx/tree/v1.0.0), specifically its stateful `ChunkDecoder` API.

The module API is designed for a single LZX stream supplied as independent container chunks:
- a new bitstream is bound for each `DecodeTo` call;
- the active LZX block reader is rebound to the new chunk;
- the sliding history window, repeated offsets, Huffman delta tables, pending block state and stream counters remain in the decoder context;
- two virtual zero bytes are supplied for final bit reads;
- Intel E8 translation is disabled explicitly for this raw XMem validation path.

This is a promising match for the observed OpenAssetTools lifecycle. It is not yet considered compatible with the game's XMem streams until both independently sourced sample CRCs match.

The validator parses all XMem blocks up front, checks nonzero sizes and bounds, skips the full five-byte extended suffix, verifies the declared aggregate output size, and decodes each compressed payload with one persistent `ChunkDecoder`. It supplies the compressed payload plus up to two actual bytes immediately following it as LZX bitstream lookahead; the dependency is pinned in `go.mod` and `go.sum`, and no third-party decoder source is vendored.

#### XMem lookahead and native API padding

The QuickBMS source must be read by container path, not generalized from its
special XCOMPRESS wrapper. In `unxmemlzx()`, the
`XCOMPRESS_FILE_IDENTIFIER_LZXNATIVE` branch iterates independently sized
sub-blocks and zeroes 16 bytes after each sub-block before calling
`XMemDecompress`. That is **not** the raw BFF XMem path used by
`nfsshift.bms`.

For raw XMem input, QuickBMS reaches the generic native API call:
`XMemDecompress(ctx, *ret_out, &ret, in, insz + MYALLOC_ZEROES)`. It passes
the complete framed stream and appends the 16-byte zero guard at the end of
the whole stream. Therefore, the special per-sub-block zeroing behavior cannot
be used as evidence that BFF payloads should be padded with zeros individually.

OpenAssetTools takes a different route: its XMem wrapper calls
`lzx_decompress(state, &input[curInputOffset], ..., srcSize, dstSize)` once
per framed block. Its LZX `ENSURE_BITS` macro reads a little-endian 16-bit word
before the input-boundary check, and the later check explicitly permits the
reader to advance up to two bytes beyond `endinp` when at least 16 bits remain.
For a payload inside the contiguous XMem entry, those bytes are the actual
following bytes (the next short header or the extended suffix). Raw
uncompressed-block copies have a separate payload-length check.

The validator supplies up to two real bytes following each payload. The source audit supports that allowance for the configured 17-bit window and the inspected samples:

- `HuffmanTree.Decode()` peeks at most 16 bits.
- With `WindowBits=17`, the position-slot table used by the decoder limits match-offset extra bits to 15.
- An LZX block header reads a 3-bit type followed by a 24-bit decoded length. The first read obtains a 16-bit word and leaves 13 cached bits; the 24-bit field therefore needs only one additional 16-bit word (two bytes).
- The only 32-bit `ReadBits` call is the optional Intel file-size field, read immediately after the stream's initial one-bit marker. Both supplied samples have that marker clear, as verified from their first LZX words (`1e20` for Alpental and `1120` for Cobra).

Thus the ordinary block-header and match-offset paths need no more than two bytes beyond a chunk's compressed payload, which the validator supplies from the contiguous XMem stream. The dependency still appends two virtual zero bytes after every supplied chunk, but the source audit does not identify a path in these configured sample streams that needs those additional bytes. This is a source-level bound, not an observation of actual decoder consumption; confirm real output and CRC behavior against trusted output before approving compatibility.

References:
- [QuickBMS unz.c, `unxmemlzx()`](https://github.com/mistydemeo/quickbms/blob/master/unz.c)
- [Shift BFF script calling raw `XMemDecompress`](https://github.com/ermo/s2u_ucp/blob/master/nfsshift.bms)
- [OpenAssetTools XMemDecompress.cpp](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/src/XMemCompress/XMemDecompress.cpp)
- [OpenAssetTools LZX bitstream implementation](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/thirdparty/lzx/lzx.c)
- [go-lzx v1.0.0 chunkdecoder.go](https://github.com/kentalee/go-lzx/blob/v1.0.0/chunkdecoder.go)

### 6. Synthetic coverage

The validator tests cover:
- short and extended XMem headers;
- mandatory extended suffix handling;
- malformed/truncated headers, payloads, and suffixes;
- a synthetic uncompressed LZX block split across two independently framed XMem chunks, verifying that the active LZX block/output state survives while the bit-reader is rebound.

The synthetic test is a lifecycle check, not proof of compatibility with the real compressed samples or all compressed Huffman block variants.

## Current measured baseline

| Sample | XMem blocks | Declared output total | Actual output | Current libmspack CRC | BFF index CRC (scope unverified) |
|---|---:|---:|---:|---|---|
| Alpental SGB | 33 | 1,061,564 | 1,061,564 | `1522755a` | `cbcbbd42` |
| Cobra 427 FSB | 42 | 1,371,328 | 1,371,328 | `666d4daf` | `6529a98d` |

The baseline was obtained with window bits 17, reset interval 0, XMem-aware input framing, 16 zero padding bytes, and both 256 KiB and 512 KiB libmspack input buffers. Both buffer sizes produced identical output CRCs. The candidate CRC values in the last column are BFF index metadata values. Their presence in the index is confirmed, but their derivation from decoded output has not yet been verified.

## Run the independent validator

From the repository root:

```sh
cd tools/xmemlzx
go test ./...
go build -o xmemlzx .
./xmemlzx -in "$HOME/storage/downloads/NFSSHIFT2U/cobra-427.fsb.xmem" \
  -out "$HOME/storage/downloads/NFSSHIFT2U/cobra-427.fsb" \
  -expected-size 1371328 -expected-crc32 6529a98d
```

For Alpental, use expected size `1061564` and CRC32 `cbcbbd42`.

Do not commit input/output game assets. A zero exit status with `crc_match=true` is required before marking the decoder compatible. The expected values are confirmed BFF index metadata CRCs, but their checksum scope is not yet established and they are not independent decoded-output references. If the decoder fails or the CRC differs, preserve the log and investigate rather than adjusting expected values.

## Why reset interval 1 is not the fix

Do not use libmspack `--reset-interval 1` as a substitute for the per-XMem bit-reader boundary.

In libmspack, reset intervals are LZX-frame resets, not XMem per-block bit-reader resets. The reset path clears recent offsets, header state, current LZX block state and Huffman code lengths. That is broader than the behavior described by the reference XMem call pattern.

References:
- [libmspack lzxd.c](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzxd.c)
- [libmspack lzx.h](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzx.h)
- [libmspack readbits.h](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/readbits.h)

## Licensing and integration boundary

- `go-lzx` is MIT-licensed and is used as a pinned external Go module; its source is not copied into this repository.
- The OpenAssetTools LZX implementation inspected above identifies as modified Wine/cabextract code under GPL-2.0-or-later. It remains a behavioral reference only.
- libmspack is LGPL-2.1, and the `lzxd_*` API used by the harness is internal/unstable rather than the public `mspack.h` API.
- The Go validator is an offline diagnostic tool. It is not yet an Android runtime decoder or a decision to add Go to the Android app.

### 11. What remains unproven

- Whether `go-lzx` decodes the exact XMem variant used by these NFS Shift 2 BFF entries.
- Whether its LZX block/tree handling matches every stream shape in the target archives.
- Whether the five-byte suffix is always zero-valued; the reference parser skips it without interpreting its contents.
- The checksum scope of the BFF index CRC32 values and exact matches against independently verified reference outputs.
