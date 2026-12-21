# XMem/LZX block-state investigation

**Status:** all 4,120 type-2 XMem entries across seven supplied BFF v3 archives decode with the pinned MIT go-lzx ChunkDecoder and compare byte-for-byte equal to an independently built OpenAssetTools LZX reference (6,391 blocks; 128,780,457 output bytes; zero failures). BFF index CRCs are separately verified as complemented CRC32 values over stored compressed bytes. Other archive variants and Android runtime integration remain outstanding.

## Executive finding

The existing diagnostic harness preserves XMem compressed-payload read boundaries, but it still presents all payloads to libmspack as one continuous LZX bitstream. That is not equivalent to the per-XMem-block decoder lifecycle used by the NFS/Shift-family reference implementation inspected here.

The earlier exact-size / apparent-wrong-CRC result came from comparing decoded-output CRCs with BFF index values that cover the compressed bytes stored in the archive. The BFF values are the bitwise complement of IEEE CRC32 over each complete stored XMem stream. The source-level lifecycle used by OpenAssetTools is confirmed, and go-lzx `ChunkDecoder` follows the same high-level boundary model. The full comparison now covers every type-2 entry in the seven supplied BFF archives. Each entry decoded to its declared size, the Go and OpenAssetTools outputs were byte-identical, and the stored-input CRC check passed. This validates these seven archives, not every possible game build or BFF variant.

## Evidence

### 1. BFF entries are raw XMem streams

The public Shift-family `nfsshift.bms` script classifies BFF entry type 2 as `XMemDecompress` and passes the compressed entry range and declared output size to that decoder. This is not the outer `XCOMPRESS_FILE_IDENTIFIER_LZXNATIVE` container format.

Reference: [nfsshift.bms](https://github.com/ermo/s2u_ucp/blob/master/nfsshift.bms).

The supplied BFF index records `6529a98d` for `audio\\cars\\cobra_427.fsb` (entry 97) and `cbcbbd42` for `tracks\\alpental\\alpental.sgb` (entry 1020). Both values equal the bitwise complement of IEEE CRC32 over the corresponding compressed XMem bytes: Cobra `9ad65672` → `6529a98d`; Alpental `343442bd` → `cbcbbd42`. Thus these TOC CRCs validate the stored compressed entry, not the decompressed output. They must not be used as expected decoded-output CRCs.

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

These source details support the validator's chosen lifecycle: fresh bit-reader per XMem chunk, persistent LZX state across chunks. A separately compiled OpenAssetTools LZX reference was run locally against all 4,120 XMem entries in seven BFF archives. The outputs compare byte-for-byte equal to the Go decoder outputs across FSB, DDS, MEB, BML, and SGB payload types. BFF TOC CRCs remain a separate checksum over the stored compressed entries, not the decoded output.

References:
- [OpenAssetTools XMemDecompress.cpp](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/src/XMemCompress/XMemDecompress.cpp)
- [OpenAssetTools lzx.c](https://github.com/Laupetin/OpenAssetTools/blob/e1e410b13757eaf7eb5fa8fce69d08928da4bab1/thirdparty/lzx/lzx.c)
- [go-lzx v1.0.0 chunkdecoder.go](https://github.com/kentalee/go-lzx/blob/v1.0.0/chunkdecoder.go)
- [go-lzx v1.0.0 block.go](https://github.com/kentalee/go-lzx/blob/v1.0.0/block.go)

### Intel E8 header check against the supplied samples

The two raw XMem files are available in the personal Library and were re-parsed locally without modifying them. In each file, the first XMem block uses the short two-byte header, so the LZX stream begins at byte offset 2. The first LZX 16-bit little-endian word is `1e20` for Alpental and `1120` for Cobra. LZX reads the most-significant bit of that word first; the optional Intel file-size flag is therefore zero in both samples.

This confirms that these two streams do not declare an Intel file size in the LZX stream header. Keeping `IntelE8Disabled` in the current validator configuration is consistent with the observed samples. The distinction between output CRCs and BFF stored-entry CRCs is explained by the checksum scope, not by Intel E8.

| Sample | First payload bytes | Intel file-size flag |
|---|---|---:|
| Alpental SGB | `1e20a96fb54c0050` | 0 |
| Cobra 427 FSB | `1120e7d1711b0030` | 0 |

This only rules out a declared Intel E8 transform for these samples. It does not validate the remaining LZX decoding semantics or replace byte-for-byte comparison with a trusted output.

### 5. Independent decoder candidate

The project now has an offline validator under `tools/xmemlzx/`. It uses the published MIT module [kentalee/go-lzx v1.0.0](https://github.com/kentalee/go-lzx/tree/v1.0.0), specifically its stateful `ChunkDecoder` API.

The module API is designed for a single LZX stream supplied as independent container chunks:
- a new bitstream is bound for each `DecodeTo` call;
- the active LZX block reader is rebound to the new chunk;
- the sliding history window, repeated offsets, Huffman delta tables, pending block state and stream counters remain in the decoder context;
- two virtual zero bytes are supplied for final bit reads;
- Intel E8 translation is disabled explicitly for this raw XMem validation path.

This matches the observed OpenAssetTools lifecycle. The decoder has completed all 4,120 type-2 entries at their declared output sizes, and all decoded bytes match the independent OpenAssetTools reference exactly. Compatibility is established for these seven supplied archives; other BFF variants and game builds remain unverified.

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

Thus the ordinary block-header and match-offset paths need no more than two bytes beyond a chunk's compressed payload, which the validator supplies from the contiguous XMem stream. The dependency still appends two virtual zero bytes after every supplied chunk, but the source audit does not identify a path in these configured sample streams that needs those additional bytes. This is a source-level bound; the separate OpenAssetTools reference run now confirms that the complete decoded outputs match byte-for-byte for all seven tested samples.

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

The synthetic test is a lifecycle check, not proof of compatibility with all compressed Huffman block variants. The CLI also has a test proving that `-expected-crc32` checks the BFF stored-stream CRC and rejects the decoded-output CRC as a substitute.

### 7. Independent byte-for-byte reference verification

To independently verify decoded output, a temporary command-line harness was built against the OpenAssetTools LZX implementation at commit `e1e410b13757eaf7eb5fa8fce69d08928da4bab1`. It uses the same documented XMem framing, one persistent `lzx_state` per entry, and one `lzx_decompress()` call per framed payload. That reference implementation creates a fresh bit reader per call while retaining LZX history and block state.

The reference executable and its corresponding source/license were built in a short-lived GitHub Actions artifact. The proprietary BFF/XMem inputs and decoded outputs were not uploaded to GitHub; all sample decoding and byte comparison ran locally. Results:

| BFF entry | Blocks | Output bytes | Output CRC32 | SHA-256 (Go and reference) | Byte-for-byte |
|---|---:|---:|---|---|---|
| `audio\\cars\\cobra_427.fsb` | 42 | 1,371,328 | `666d4daf` | `f4431d73e64e020f70548a656e0b4a577bd816e29bed484ee39d16af9cc5001d` | Yes |
| `tracks\\alpental\\alpental.sgb` | 33 | 1,061,564 | `1522755a` | `62e02e9dfc3d4bae582c5c1b750bdd2ff1f068f2d33e53e1b6dac54bb96cbb5f` | Yes |
| `audio\\cars\\2010.fsb` | 35 | 1,136,352 | `69b9fad9` | `523baa10fa6e510ce7198c530ab4c39ba817d394e272aa16a41eade62be72951` | Yes |
| `audio\\cars\\ai\\cobra_427_ai.fsb` | 14 | 451,744 | `b5cf869d` | `64f0b685eab2fb3fda5ff403049531558637fdc2c0378c773816966d0b4f9d38` | Yes |
| `vehicles\\ac_cobra_427\\ac_cobra_427_mask.dds` | 17 | 524,416 | `b89a3924` | `45a3e8be61e1bc7c6d3b72b0f46dc5f855d79f04513ba588cfb6fdaa1adcd0c2` | Yes |
| `tracks\\alpental\\gen_rl_euro_gantry_frame_loda.meb` | 8 | 235,692 | `52d73e0e` | `c970b2cf1925cb42d6bc6c9c1d06f2189f484cfede52066ad8867e2cd7b72c3f` | Yes |
| `tracks\\_data\\racelines\\alpental.bml` | 14 | 451,788 | `4a0fa628` | `6dd168af6e23840c9b71f80b2205776ac5085ff5f08815db8fd8374d4bc12b59` | Yes |

This is stronger than CRC agreement: the complete decoded byte arrays compare equal for all 4,120 type-2 entries across seven supplied archives. The reference implementation is GPL-2.0-or-later; its source and license were kept outside the repository and were not copied here. This establishes compatibility for these archives, not universal compatibility with every game build or BFF variant.

## Current measured baseline

| Sample | XMem blocks | Declared / actual output | Go output CRC32 | OpenAssetTools CRC32 | Output SHA-256 (both) | Byte equality | Stored-stream CRC32 | BFF index CRC32 |
|---|---:|---:|---:|---|---|---|---:|---:|
| Alpental SGB | 33 | 1,061,564 / 1,061,564 | `1522755a` | `1522755a` | `62e02e9dfc3d4bae582c5c1b750bdd2ff1f068f2d33e53e1b6dac54bb96cbb5f` | Yes | `343442bd` | `cbcbbd42` |
| Cobra 427 FSB | 42 | 1,371,328 / 1,371,328 | `666d4daf` | `666d4daf` | `f4431d73e64e020f70548a656e0b4a577bd816e29bed484ee39d16af9cc5001d` | Yes | `9ad65672` | `6529a98d` |
| Cobra 2010 FSB | 35 | 1,136,352 / 1,136,352 | `69b9fad9` | `69b9fad9` | `523baa10fa6e510ce7198c530ab4c39ba817d394e272aa16a41eade62be72951` | Yes | `44b95269` | `bb46ad96` |
| Cobra 427 AI FSB | 14 | 451,744 / 451,744 | `b5cf869d` | `b5cf869d` | `64f0b685eab2fb3fda5ff403049531558637fdc2c0378c773816966d0b4f9d38` | Yes | `e1a7b55a` | `1e584aa5` |
| Cobra mask DDS | 17 | 524,416 / 524,416 | `b89a3924` | `b89a3924` | `45a3e8be61e1bc7c6d3b72b0f46dc5f855d79f04513ba588cfb6fdaa1adcd0c2` | Yes | `76407f2b` | `89bf80d4` |
| Alpental gantry MEB | 8 | 235,692 / 235,692 | `52d73e0e` | `52d73e0e` | `c970b2cf1925cb42d6bc6c9c1d06f2189f484cfede52066ad8867e2cd7b72c3f` | Yes | `f364c587` | `0c9b3a78` |
| Alpental racelines BML | 14 | 451,788 / 451,788 | `4a0fa628` | `4a0fa628` | `6dd168af6e23840c9b71f80b2205776ac5085ff5f08815db8fd8374d4bc12b59` | Yes | `17f98873` | `e806778c` |

The Go decoder used window bits 17, one persistent `ChunkDecoder`, and up to two actual lookahead bytes after each XMem payload. The independent reference used OpenAssetTools' `lzx_state` and called `lzx_decompress()` once per XMem payload, preserving state while creating a fresh bit reader for each call. All seven outputs are byte-for-byte identical. Separately, each BFF index CRC equals the one's complement of IEEE CRC32 over the complete stored XMem entry; these are compressed-entry checksums, not decoded-output checksums. Output headers are `FSB4` (Cobra/2010/AI FSB), ` BGS` (Alpental SGB), `DDS ` (Cobra mask), `BLMY` (Alpental BML), and the observed four-byte MEB prefix `00000001` (Alpental gantry MEB).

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

For Alpental, use expected size `1061564` and stored-stream CRC32 `cbcbbd42`.

Do not commit input/output game assets. A zero exit status with `stored_crc32_match=true` confirms that the input XMem stream matches the BFF index's stored-entry CRC; it does not itself validate decoded bytes. For the seven samples listed above, a separate OpenAssetTools reference run has established byte-for-byte output equality. Repeat that independent comparison on additional samples before extending the compatibility claim. If decoding fails or the stored CRC differs, preserve the log and investigate rather than adjusting expected values.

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

- Whether the same byte-for-byte compatibility holds for other BFF versions/flags, game editions, platforms, or archives not included in the seven supplied samples.
- Whether the five-byte extended-block suffix is always zero-valued; the reference parser skips it without interpreting its contents.
- Decoding of type-1 zlib and type-3 Oodle entries.
- Android runtime integration, performance, memory use, and lifecycle behavior.


## Full seven-archive validation update (2026-12-17)

The seven-entry proof described in the original report has been expanded to all type-2 XMem entries in the seven supplied BFF v3 archives. The Go ChunkDecoder and independent OpenAssetTools reference produced byte-identical output for 4,120 entries / 6,391 blocks / 128,780,457 output bytes, with zero failures. Each Go run also verified the BFF complemented stored-input CRC. See [the complete per-archive report](game-build-notes/xmem-byte-comparison-all-entries.md).
