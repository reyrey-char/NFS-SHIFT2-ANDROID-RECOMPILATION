# XMem decompression research for Shift 2 BFF

**Status:** the pinned Go XMem/LZX decoder now matches an independent OpenAssetTools reference byte-for-byte for all 4,120 type-2 entries in seven supplied v3 BFF archives. BFF index CRCs validate stored compressed input, not decoded output. Android runtime integration and other archive variants remain unverified.

## What the Shift-family extraction script does

The public [nfsshift.bms](https://aluigi.altervista.org/bms/nfsshift.bms) script explicitly lists Need for Speed: Shift 2. For each BFF entry it reads:
- `OFFSET`: 64-bit payload offset;
- `ZSIZE`: compressed payload size;
- `SIZE`: expected uncompressed size;
- `TYPE`: compression selector.

For `TYPE == 2`, the script selects `XMemDecompress` and calls the equivalent of `clog NAME OFFSET ZSIZE SIZE`. The observed PC samples have `X12d == 0`, so the script's X12d encryption adjustment is not enabled for these files.

## QuickBMS implementation findings

The public [QuickBMS source](https://github.com/mistydemeo/quickbms/blob/master/unz.c) contains `unxmemlzx`. Its generic/raw XMem path:
- creates an `XMEMCODEC_DEFAULT` decompression context;
- passes no explicit codec parameters unless a dictionary parameter is supplied;
- passes the expected output capacity to `XMemDecompress`;
- adds 16 zero-padding bytes to the compressed input length;
- destroys the decompression context after the call.

In the inspected source, this path is guarded by `WIN32`; the non-Windows branch reports that XMemDecompress is implemented only on Windows. QuickBMS is GPL-2.0, so its implementation must not be copied into this project without resolving the applicable license obligations.

## Direct payload observations

The smallest TYPE=2 entries previously sampled were:
- AC Cobra: `vehicles\\ac_cobra_427\\ac_cobra_427_turbo.aud`, compressed size 254 bytes, expected output 915 bytes; prefix `ff 03 93 00 f4 00 10 32...`.
- Alpental: `tracks\\alpental\\occluderheight03.meb`, compressed size 234 bytes, expected output 368 bytes; prefix `ff 01 70 00 e0 00 10 01...`.

These prefixes have not been decoded or proven to be standalone LZX streams.

## Cross-platform LZX candidate

[Unleashed Recomp for Android](https://github.com/sansnope/unleashedrecomp-android) includes `tools/x_decompress/x_decompress.cpp`, an Android-oriented C++ utility using libmspack's `lzxd.c`. Its wrapper expects an Xbox XCompress container header with signature `0xFF512EE` and explicit window/block/size fields.

This is a useful native LZX dependency and build reference, but **not a drop-in BFF decoder**: the BFF TYPE=2 path is passed directly to the generic XMemDecompress API using the BFF entry sizes. The observed BFF payload prefixes do not establish that the XCompress wrapper header is present. Do not adapt it by guesswork.

## Decoder acceptance criteria

1. Confirm the exact raw TYPE=2 stream framing used by these BFF entries.
2. Obtain a known-good decompressed output for a small entry from an independent compatible decoder.
3. Establish LZX window/partition parameters and whether each entry is an independent stream.
4. Add bounded input/output handling and checked arithmetic; never trust BFF sizes without caps.
5. Apply the 16-byte input padding only in a private zero-filled buffer.
6. Verify the complemented stored-input CRC32, exact decoded output length, and byte-for-byte output against an independent decoder across multiple entries.
7. Test malformed/truncated streams and oversized output declarations.
8. Confirm dependency licensing is compatible with the Android distribution.

## References

- [NFS Shift / Shift 2 BFF QuickBMS script](https://aluigi.altervista.org/bms/nfsshift.bms)
- [QuickBMS source and XMem implementation](https://github.com/mistydemeo/quickbms/blob/master/unz.c)
- [Unleashed Recomp Android LZX utility](https://github.com/sansnope/unleashedrecomp-android/blob/f65c40ba2788ebd7318361670bcbb82cfdef6ae8/tools/x_decompress/x_decompress.cpp)
- [XMemDecompress padding discussion](https://www.zenhax.com/viewtopic.php@t=15851.html)


## New block-framing clue (not yet a decoder)

A source search located `Compression.LZX.pas` in the RAGE Console Texture Editor. Its `ReadBlockSize` routine documents two block-header forms:
- If the first byte is `0xFF`, read a five-byte header: 16-bit big-endian uncompressed size followed by 16-bit big-endian compressed size.
- Otherwise, read a two-byte big-endian compressed size and assume an uncompressed block size of `0x8000` (32 KiB).

It initializes an LZX decoder with window parameter 17 and feeds each block to it. This is a useful independent format clue, but the project does not provide a verified portable decoder implementation in that Pascal unit; its decoder calls are external DLLs. The repository has no declared license in GitHub metadata, so its code is not copied.

The previously observed BFF TYPE=2 payload prefixes fit this header hypothesis:
- Cobra prefix `FF 03 93 00 F4`: declares 915 output bytes and 244 compressed bytes, matching the BFF entry's 915-byte expected output.
- Alpental prefix `FF 01 70 00 E0`: declares 368 output bytes and 224 compressed bytes, matching the BFF entry's 368-byte expected output.

In each sampled entry, the BFF compressed size was five bytes larger than the first header plus declared compressed block (`254 - (5 + 244) = 5`; `234 - (5 + 224) = 5`). The user ran the extractor and framing inspector on both payloads. Both JSON reports confirm one valid `extended_ff` block whose declared output exactly matches the BFF expected output, followed by exactly five zero bytes (`00 00 00 00 00`). Thus the five-byte suffix is now observed as zero-filled in two independent entries, not arbitrary trailing data. This makes padding a stronger hypothesis, but does not prove whether the suffix is format padding, an API compatibility guard, or another container convention. Preserve all five bytes until a decoder test establishes how they must be handled. Neither payload has been decompressed and neither CRC has been verified.

New local tools:
- `scripts/extract_bff_entry.py` extracts one exact named TYPE=2 compressed payload from a local BFF archive. It does not decompress or alter the archive.
- `scripts/inspect_xmem_blocks.py` checks the candidate block headers, declared sizes, bounds, and trailing bytes. It does not decode LZX, verify CRC, or claim the framing hypothesis is proven.

### Next validation gate

Completed for one real TYPE=2 payload from each sample archive: both framing reports are valid, each contains one block, and each block's declared output equals the BFF expected output. Both entries end in five zero bytes. Next, inspect additional TYPE=2 entries (including at least one multi-block candidate) to determine whether the zero suffix is consistent. Then build a separate native LZX decoder harness that preserves the full input initially; compare exact output length and CRC32 against a known-good reference before deciding whether the suffix is padding or required input.


## Multi-block payload observation: Alpental SGB

A larger TYPE=2 entry, `tracks\\alpental\\alpental.sgb`, was extracted from the user-provided Alpental BFF and inspected without decompression. The BFF entry declares 1,061,564 uncompressed bytes, 212,732 compressed bytes, and CRC32 `cbcbbd42`.

The framing inspector reports 33 contiguous blocks:
- Blocks 0–31 use the candidate two-byte `short_32k` header and each declare 32,768 output bytes.
- Block 32 uses the candidate five-byte `extended_ff` header and declares 12,988 output bytes.
- The declared output sum is exactly `32 * 32,768 + 12,988 = 1,061,564`, matching the BFF entry size.
- The final framed payload byte is at offset 212,727; the extracted input is 212,732 bytes, leaving five trailing zero bytes (`00 00 00 00 00`).

This is the first inspected multi-block real entry and confirms that the candidate framing inspector can account for a mixed short-block/final-extended-block layout with an exact declared output total. It also shows the same five-zero-byte suffix seen in the two small single-block samples. These are structural observations only: no LZX block has been decoded, no stream-independence or window behavior has been established, and the entry CRC32 has not been verified. The header interpretation remains a hypothesis until a compatible decoder produces the exact expected bytes and CRC.

### Updated next validation gate

Inspect another multi-block entry from a different BFF archive and at least one stored/uncompressed entry as a control. **The cross-archive multi-block check is now complete** for Alpental SGB and Cobra 427 (details below). The remaining gate is a separate, license-compatible native decoder harness, initially passing the complete extracted input including all five zero bytes. Verify exact output length and BFF CRC32 across both entries before deciding how the suffix and block boundaries must be handled.


## Stateful LZX decoder reference and portable candidate

A second-party implementation reference was inspected in the RAGE Console Texture Editor's `Compression.LZX.pas`:
- Its block reader matches the candidate framing used by `inspect_xmem_blocks.py`: a two-byte big-endian compressed size with an assumed 0x8000 output, or a five-byte `0xFF` header containing 16-bit big-endian output and compressed sizes.
- In its active `Codec = 0` path it calls `LZXinit(17)` once, then loops over the framed chunks and calls `LZXdecompress(input, compressed_size, output, uncompressed_size)` for each chunk. It does not reinitialize the LZX state inside that loop.
- The same source declares the XMem context APIs and includes a commented alternative using `XMemCreateDecompressionContext(XMEMCODEC_LZX, ..., XMEMCOMPRESS_STREAM)` plus `XMemDecompressStream`. This is useful corroborating context, but the active path depends on external DLLs not included in that source file.

This reference therefore strengthens (but does not prove for Shift 2) the hypothesis that the 32 KiB chunks are sequential pieces of a stateful LZX stream. A decoder harness must preserve one decoder state across all chunks, feed only each chunk's compressed bytes in order, and request the corresponding output length. Do not reset the decoder per chunk unless a known-good reference proves that behavior.

### Portable decoder candidate and public-API constraint

The upstream [libmspack LZX decoder](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzxd.c) remains an algorithm candidate, but **its `lzxd_init` / `lzxd_decompress` / `lzxd_free` functions are declared in the internal `mspack/lzx.h` header, not the documented public `mspack.h` interface**. The upstream README's extra permission for incorporating libmspack source explicitly says not to use function calls, structures, or definitions that are not in public `mspack.h`. Therefore, a wrapper that directly calls `lzxd_*` cannot be treated as cleared for source inclusion under that extra permission. Do not vendor that wrapper into this project. A standards-compliant separate-library route or a different decoder with a suitable public API and license must be established first. The implementation is also not proven compatible with this exact XMem stream variant.

A BSD-licensed ReXGlue wrapper was also found using the same internal libmspack LZX interface. Its wrapper license does not remove the underlying libmspack API and LGPL constraints; it is reference material only and is not copied.

The candidate test input should be constructed by concatenating each framed block's compressed payload in order, omitting only the external size headers. Keep the five trailing zero bytes for the initial test. Use one persistent decoder state with window 17 if the selected decoder supports that configuration. Record decoder mode, consumed compressed bytes, produced bytes, errors, and CRC32. Compare against both BFF targets: Alpental SGB CRC32 `cbcbbd42` and Cobra 427 FSB CRC32 `6529a98d`. A failed test is not proof the framing is wrong: investigate regular LZX versus LZX-DELTA, Intel E8 transform behavior, padding, and bitstream continuity separately.

### Licensing and implementation guardrails

- libmspack is LGPL-2.1. Its README grants extra source-inclusion permission only under stated conditions, including the restriction to the public `mspack.h` interface. Review the complete license and distribution model before selecting any integration route.
- Do not copy QuickBMS code (GPL-2.0) into the Android project.
- Do not copy code from a repository whose applicable license has not been established.
- Keep the first decoder harness separate from the Android runtime. Promote it into the NDK build only after it decodes multiple real entries with exact output lengths and CRC32 values.


## Multi-block payload observation: AC Cobra 427 FSB

A second multi-block TYPE=2 entry was extracted from `AC_Cobra_427.bff`: `audio\\cars\\cobra_427.fsb`. The BFF entry declares 1,371,328 uncompressed bytes, 1,010,178 compressed bytes, and CRC32 `6529a98d`.

The user-provided extracted payload was inspected directly (not only through its JSON report). Its SHA-256 is `e95fd81cb3233dd95ea2491200489f1dfdcdc884694a4246e1742c9ef8c76668`. The candidate framing parser found:
- 42 contiguous blocks: blocks 0–40 use the two-byte `short_32k` header and each declare 32,768 output bytes.
- Block 41 uses the five-byte `extended_ff` header and declares 27,840 output bytes.
- The declared output sum is exactly `41 * 32,768 + 27,840 = 1,371,328`, matching the BFF entry size.
- The final framed payload byte is at offset 1,010,173; the extracted file is 1,010,178 bytes, leaving five trailing zero bytes (`00 00 00 00 00`).

Together with Alpental SGB (33 blocks; 32 full 32 KiB blocks plus a 12,988-byte final block), this is a second real multi-block entry from a different BFF archive. Both have contiguous candidate framing, exact declared output totals, and the same five-zero-byte suffix. This substantially strengthens the framing hypothesis, but neither entry has been decompressed and neither CRC has been verified. The suffix's role remains unproven.

### Updated decoder test gate

The next test should use one persistent decoder state across all framed chunks, initialized with the 17-bit window suggested by the independent RAGE Console Texture Editor reference. Strip only the external chunk headers, concatenate compressed chunk bytes in order, and initially retain all five trailing zero bytes. Test regular LZX and LZX-DELTA explicitly if the chosen decoder supports both; do not infer the codec variant from framing alone. Record consumed input, produced output, decoder errors, and CRC32. Required exact targets:
- Alpental SGB: 1,061,564 output bytes; CRC32 `cbcbbd42`.
- AC Cobra 427 FSB: 1,371,328 output bytes; CRC32 `6529a98d`.

A failure on one entry is not sufficient to reject the block framing. Investigate bitstream continuity, per-chunk alignment, reset behavior, LZX variant, Intel E8 transform, and the five-byte suffix independently.


## Candidate decoder-input preparation

Added `scripts/prepare_xmem_lzx_stream.py`. It reuses the candidate framing parser, removes only each candidate block-size header, concatenates compressed block payloads in their original order, and preserves every byte after the final framed block. It writes a SHA-256 report for both the original payload and prepared candidate stream. This is a preprocessing utility only: it does not decode LZX, validate the codec mode, or verify the BFF CRC.

The utility was run against the two user-provided payloads:

| Entry | Blocks | Original input | Prepared candidate stream | Preserved suffix | Prepared SHA-256 |
|---|---:|---:|---:|---:|---|
| Alpental SGB | 33 | 212,732 B | 212,663 B | 5 zero bytes | `2809e046253268b75401423fbeea163623aa52c19a247288bbe9ad4fb7af4464` |
| Cobra 427 FSB | 42 | 1,010,178 B | 1,010,091 B | 5 zero bytes | `f6a0c4be9edf2d64e19f03fbc32c139e6152e6a36750f4ca5b2f9d8a249aa66c` |

Both reports explicitly retain `decompressed=false` and `crc_verified=false`. The resulting files are local test artifacts and are not committed to Git.


## Independent raw BFF/XMem LZX wrapper reference

The MIT-licensed [UEViewer](https://github.com/gildor2/UEViewer) contains an independent Xbox 360 LZX path in `Unreal/UnCoreCompression.cpp` (the non-XDK branch):
- Its input callback recognizes the same two candidate block forms: a five-byte `0xFF` header with output and compressed sizes, or a two-byte big-endian compressed size for a 32 KiB output block.
- It presents the framed blocks as one input stream to a single `lzxd_stream`.
- It initializes that state once per compressed entry with window bits 17, reset interval 0, a 256 KiB input buffer, and the known total output length, then calls the decoder once for the full output.

This is the closest independent source match so far for the raw BFF TYPE=2 block layout and supports testing a continuous stateful LZX stream across blocks. It is still not proof that Shift 2 uses byte-for-byte CAB LZX semantics. UEViewer's wrapper is MIT, but its decoder path calls libmspack's internal `lzxd_*` interface; no source was copied, and the libmspack public-API/license restriction above still applies.

By contrast, the Unleashed Recomp Android `x_decompress.cpp` utility expects an outer Xbox XCompress header (`0xFF512EE`) and creates a fresh LZX state for each compressed block. That is a different outer container and should not be treated as evidence that Shift 2 BFF blocks reset independently. Keep per-block reset as a fallback hypothesis only if the continuous-state test fails.

## Public-API decoder experiment: synthetic CAB adapter

The Microsoft Cabinet format provides a way to exercise libmspack through its documented public CAB decompressor instead of calling internal `lzxd_*` functions directly. A CAB folder identifies LZX compression and its window size; each `CFDATA` record carries compressed and uncompressed lengths. The official MS-CAB specification permits a zero checksum when no checksum is supplied.

Added `scripts/wrap_xmem_as_cab.py`. It creates a synthetic one-file CAB:
- maps the candidate XMem block payloads to one CAB `CFDATA` record each;
- sets LZX window bits to 17 by default (`typeCompress = 0x1103`);
- appends the original trailing bytes to the final `CFDATA`;
- optionally adds further zero padding with `--extra-zero-padding`;
- checks the CAB 16-bit per-block size limits and emits a SHA-256 report.

This is only a format adapter. It does not decode data and does not prove that the XMem stream is compatible with CAB LZX. The adapter has been run on both user-provided payloads:

| Entry | CAB size | CFDATA blocks | CAB SHA-256 |
|---|---:|---:|---|
| Alpental SGB | 212,999 B | 33 | `14b571b6772c82fd22bc597cc9c3602051fcbc70f0062f1c5218f762d640d97c` |
| Cobra 427 FSB | 1,010,499 B | 42 | `b436911b2ef8d65b19ab8630275b414acc4e27e3b62adb17e9f855119a310e5b` |

No output has been decompressed and neither BFF CRC has been checked. The generated CABs are local test artifacts and are not committed.

### On-device test procedure

Termux currently packages `cabextract`. After pulling the repository update, run:

```bash
pkg install cabextract

cd ~/NFS-SHIFT2-ANDROID-RECOMPILATION

python scripts/wrap_xmem_as_cab.py \
  "$HOME/storage/downloads/NFSSHIFT2U/alpental-sgb.xmem" \
  --expected-size 1061564 \
  --output "$HOME/storage/downloads/NFSSHIFT2U/alpental-sgb-test.cab"

mkdir -p "$HOME/storage/downloads/NFSSHIFT2U/alpental-cab-out"
cabextract -d "$HOME/storage/downloads/NFSSHIFT2U/alpental-cab-out" \
  "$HOME/storage/downloads/NFSSHIFT2U/alpental-sgb-test.cab"

python -c 'from pathlib import Path; import zlib; p=(Path.home() / "storage/downloads/NFSSHIFT2U/alpental-cab-out/payload.bin").read_bytes(); print("size=",len(p),"crc32=",f"{zlib.crc32(p)&0xffffffff:08x}")'
```

A correct Alpental result must be exactly 1,061,564 bytes with CRC32 `cbcbbd42`. Repeat for Cobra using expected size 1,371,328 and CRC32 `6529a98d`. If the first CAB attempt fails, preserve its error output; a second controlled attempt can add 16 more zero bytes with `--extra-zero-padding 16`. A CAB parse error, decoder error, size mismatch, or CRC mismatch must be reported as a failed compatibility test, not silently treated as a framing failure.



## Synthetic CAB experiment results and next discriminator

The user ran the generated Alpental SGB and Cobra 427 FSB CAB files through Termux `cabextract`. Both CABs were accepted and extracted without errors, and both output lengths exactly matched the BFF declarations. However, the output CRC32 values did **not** match the BFF entry CRCs:

| Entry | Output size | Expected CRC32 | Extracted CRC32 | Result |
|---|---:|---|---|---|
| Alpental SGB | 1,061,564 B | `cbcbbd42` | `1522755a` | size matches; content fails |
| Cobra 427 FSB | 1,371,328 B | `6529a98d` | `666d4daf` | size matches; content fails |

This is evidence that CAB parsing and output sizing work, **not** evidence that the synthetic CAB represents the original XMem stream correctly. Do not mark decompression or CRC validation complete, and do not add arbitrary zero padding as the next default action.

### Leading decoder-mode hypothesis: Intel E8 transform

The libmspack LZX implementation reads a one-bit stream header indicating whether an Intel filesize follows. It applies the Intel E8 post-processing only when that filesize is nonzero, an E8 symbol was observed, and the frame is within the transform's range. This behavior is visible in the upstream `lzxd.c` implementation: [libmspack lzxd.c](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzxd.c).

Because CAB extraction produced the exact output lengths but incorrect CRCs, the E8 transform is now a concrete hypothesis to test—not a proven cause. Other remaining possibilities include regular LZX versus XMem-specific LZX mode, window/configuration mismatch, chunk boundary/alignment semantics, and suffix handling.

### Next decoder experiment

1. Preserve the current CAB results as a failed compatibility test; do not overwrite them.
2. Use a decoder harness that can report the LZX Intel header/filesize and expose whether E8 post-processing ran.
3. Compare otherwise-identical decoding with E8 post-processing enabled versus disabled, without changing the compressed bytes or block order.
4. Record exact output length, CRC32, decoder error, consumed input, and whether the E8 transform ran for both real entries.
5. Only after that, isolate regular LZX versus LZX-DELTA, reset behavior, and trailing-zero handling.

The public CAB experiment is therefore complete as a structural test but failed the content-integrity gate. No decoder has yet produced a BFF-CRC-matching output.



## Independent XMem-style block decoder reference: vgmstream

An additional independent implementation was inspected in vgmstream's `src/meta/xnb_streamfile.h` (pinned source revision `cd98dc3337de202a7bf641a3e6e718546f1ecb99`). Its optional XNB LZX path recognizes the same two block headers:
- `0xFF` + 16-bit BE output size + 16-bit BE compressed size;
- otherwise, 16-bit BE compressed size and an assumed 32 KiB output.

Unlike the synthetic CAB adapter, this wrapper calls a block-oriented `lzx_decompress(state, src, dst, src_size, dst_size)` for each chunk while retaining one decoder state across chunks. It initializes the decoder once per entry and resets it only when the containing stream is reset. This independently corroborates the candidate header layout and gives a useful API shape for a future harness. It is an XNB implementation, not a Shift 2 decoder validation; its window setting is 16, so it does not establish Shift 2's window parameter. No code was copied.

Source: [vgmstream xnb_streamfile.h](https://github.com/vgmstream/vgmstream/blob/cd98dc3337de202a7bf641a3e6e718546f1ecb99/src/meta/xnb_streamfile.h).

## CAB LZX Intel E8 header behavior

The inspected libmspack `lzxd.c` reads an initial LZX stream header bit. If set, it reads a 32-bit Intel filesize; E8 post-processing is only applied when that value is nonzero and the decoder has marked the stream as containing the E8 symbol (or an uncompressed LZX block). The transform skips the final 10 bytes of each output frame and is limited to early frames. Therefore E8 is a concrete variable in the CAB experiment, but the CRC mismatches do not prove it is the cause. The public `cabextract` CLI does not provide a simple per-run switch to disable this transform.

The next harness should preserve one decoder state across original XMem chunks and expose the Intel header/filesize and E8 decision. Compare transformed and untransformed output while holding framing, window, chunk order, and suffix bytes constant. Also test whether the decoder expects standard LZX or LZX-DELTA; do not change multiple variables in one experiment.

## Decoder candidate audit: CHMLib and Xbox 360 LDI

The vgmstream XNB wrapper points to the CHMLib LZX implementation (src/utils/lzx.c and lzx.h in vgmstream's source tree). This is a useful stateful block API reference, but it is **not yet an approved project dependency**:

- CHMLib is distributed under LGPL-2.1. Its README records that Stuart Caie granted permission to re-license the LZX decompressor under LGPL for distribution with CHMLib; that permission should not be generalized into a permissive/MIT license for arbitrary extraction or reuse.
- The decoder entry points lzx_init, lzx_decompress, lzx_reset, and lzx_teardown are exposed by CHMLib's internal src/lzx.h, not a stable public high-level CHM API.
- vgmstream's optional XNB path sets a 16-bit window. Its matching block framing and stateful call pattern are valuable evidence, but neither the window size nor XNB-specific behavior is proof of Shift 2 compatibility.
- Therefore do not copy lzx.c, vendor it, or make it part of the Android runtime until the exact source provenance, applicable permission, LGPL distribution obligations, and target window/stream semantics have been reviewed.

References:
- [CHMLib COPYING (LGPL-2.1)](https://github.com/jedwing/CHMLib/blob/master/COPYING)
- [CHMLib README and LZX re-licensing note](https://github.com/sumatrapdfreader/chmlib/blob/master/README)
- [CHMLib LZX header](https://github.com/sumatrapdfreader/chmlib/blob/master/src/lzx.h)
- [vgmstream's pinned XNB wrapper](https://github.com/vgmstream/vgmstream/blob/cd98dc3337de202a7bf641a3e6e718546f1ecb99/src/meta/xnb_streamfile.h)

A separate Xbox 360-oriented candidate also surfaced: [Xenia's LZX interface](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/cpu/lzx.h) is marked BSD-licensed and models the Xbox 360 kernel's LZX/LDI behavior. This is potentially useful for a comparison experiment, but its documented use is XEX normal-image/delta decompression, not the generic XMemDecompress path used by the PC BFF extractor. It must not be treated as a drop-in decoder without a format-level match.

### Updated decoder selection decision

No candidate is selected for integration yet. Keep the decoder experiment isolated from the Android runtime. The next investigation should compare the exact XMem default-codec semantics against:
1. CHMLib's standard stateful LZX block API (with licensing constraints recorded above);
2. Xenia's BSD Xbox 360 LDI implementation as a separate hypothesis, not an assumed equivalent;
3. libmspack's public CAB API only as a control, because the existing CAB output sizes matched but both BFF CRCs failed.

For each experiment, preserve original XMem chunk boundaries and suffix bytes, record window and reset configuration, expose Intel/E8 behavior where applicable, and require exact output length plus BFF CRC32 before calling a path compatible.

## PC XMem versus Xbox 360 LDI: decoder path correction

A source-level check of QuickBMS's `unxmemlzx()` confirms two distinct paths:
- On Windows, QuickBMS declares and calls Microsoft's `XMemCreateDecompressionContext` / `XMemDecompress` APIs.
- In the non-Windows build, the implementation is delegated to `appDecompressLZX` (documented by the maintainer in the [QuickBMS XMem discussion](https://reshax.com/topic/8426-xmemdecompress-error-with-non-xdk-implementation/)).

This means the target PC BFF path is Microsoft's PC XMem default codec, not automatically the Xbox 360 kernel LDI decoder. Xenia's BSD LDI implementation is now demoted to a secondary comparison hypothesis; do not use it as the primary decoder candidate.

Two independent source references reinforce the likely LZX configuration:
- QuickBMS maintainer discussion says the libmspack wrapper's historical hardcoded window sizes were 21 for CAB and 16 for CHM, while XMem required 17; the wrapper was being extended to accept arbitrary parameters. [QuickBMS forum discussion](http://zenhax.com/viewtopic.php@t=556&start=200.html)
- UEViewer's non-XDK Xbox 360 LZX path initializes libmspack with window bits 17, reset interval 0, a 256 KiB input buffer, and the known output size, then decompresses the complete supplied stream. This is a useful configuration reference, not proof that the BFF stream is byte-for-byte identical. [UEViewer source](https://github.com/gildor2/ueviewer/blob/a0bfb468d42be831b126632fd8a0ae6b3614f981/Unreal/UnCoreCompression.cpp)

The existing CAB experiment used window bits 17, but a CAB wrapper is still only an indirect route: its framing, folder stream behavior, and Intel E8 processing may differ from calling the LZX stream decoder directly on the concatenated XMem payload. Therefore its matching output sizes and failing CRCs do not rule out a correctly configured direct stream decoder.

### Revised next experiment

1. Use the existing prepared stream (all original XMem block headers stripped and payloads concatenated in order) as the direct LZX input candidate.
2. Configure a stateful LZX decoder with window bits 17, reset interval 0, 256 KiB input buffer, and the BFF-declared output size.
3. Record whether the decoder accepts the initial Intel header and whether E8 post-processing is applied.
4. Keep the five original trailing zero bytes and any additional 16-byte API padding as separate, explicit variants; do not merge them into one unexplained input.
5. Require exact output size and the original BFF CRC32 for both Alpental SGB and Cobra 427 FSB.

This is a diagnostic experiment only. The libmspack internal `lzxd_*` API is not a public API and has LGPL obligations; do not vendor it or integrate it into Android without a compliant dependency decision. No third-party source code was copied.

## Isolated direct-stream LZX harness (diagnostic only)

Added project-owned glue:
- `scripts/xmem_lzx_harness.c` calls libmspack's internal `lzxd_init()`, `lzxd_decompress()`, and `lzxd_free()` API.
- `scripts/build_xmem_lzx_harness.sh` compiles the glue against a separate libmspack source checkout supplied through `LIBMSPACK_SRC`.
- No libmspack source, binary, or proprietary game payload is stored in this repository. The internal `lzxd_*` API remains an implementation detail, not a stable public API. libmspack is LGPL-2.1; review its license and distribution requirements before redistributing any linked/combined executable.

Build on Termux or Linux (requires a C compiler and Git):
```sh
git clone https://github.com/kyz/libmspack.git "$HOME/libmspack"
git -C "$HOME/libmspack" checkout 4df0e3d2ba6557ff54574a7182888f8546815315
export LIBMSPACK_SRC="$HOME/libmspack"
bash scripts/build_xmem_lzx_harness.sh
```

The harness accepts the prepared concatenated stream produced by `prepare_xmem_lzx_stream.py`. Example:
```sh
build/xmem_lzx_harness \
  --input "$HOME/storage/downloads/NFSSHIFT2U/alpental-sgb.lzx" \
  --output "$HOME/storage/downloads/NFSSHIFT2U/alpental-regular.bin" \
  --expected-size 1061564 \
  --window-bits 17 --reset-interval 0 --input-buffer 262144 \
  --mode regular
```

Run controlled variants without overwriting previous outputs:
- `--mode regular` versus `--mode delta` (separate format hypothesis).
- `--extra-zero-padding 0` versus `--extra-zero-padding 16` (API/input-padding hypothesis).
- Keep window 17, reset interval 0, input buffer 262144, source bytes, and expected size fixed for each comparison.

The harness reports decoder return code, actual/expected output length, output CRC32, input bytes read/supplied, Intel header/filesize, whether the E8 symbol was seen, and whether Intel transform conditions were eligible. The current harness observes E8 state; it does not disable or patch the E8 transform. A successful decoder return is not sufficient: require exact output size and BFF CRC32 (`cbcbbd42` for Alpental SGB; `6529a98d` for Cobra 427 FSB).

The harness has been run against the user's private Alpental SGB and Cobra 427 FSB samples. With window 17, reset interval 0, and a 256 KiB input buffer, both runs return `MSPACK_ERR_OK`, consume the complete prepared stream, decode all frames, and produce the exact BFF-declared output length. However, CRC32 values are `1522755a` (Alpental; target `cbcbbd42`) and `666d4daf` (Cobra; target `6529a98d`). Adding 16 zero bytes leaves both outputs and CRCs unchanged. Delta mode fails before producing output. A reset interval of 16 emits `WARNING; invalid reset interval detected during LZX decompression` and stops after 16 frames / 524,288 bytes for both samples (Alpental CRC `ed61a97c`; Cobra CRC `aa98d290`). Therefore neither reset interval 0 nor 16 is a verified match for Microsoft's PC XMem default codec, and the 512 KiB XMem partition clue must not be equated with libmspack's frame reset interval. The harness remains diagnostic-only and is not part of Android runtime.


## Direct LZX harness results: first real multi-block validation

The user ran the harness against two private BFF entries after `prepare_xmem_lzx_stream.py` removed the candidate external block-size headers.

| Sample | BFF output size | BFF target CRC32 | libmspack reset 0 size / CRC32 | Result |
|---|---:|---|---|---|
| Alpental SGB | 1,061,564 | `cbcbbd42` | 1,061,564 / `1522755a` | Exact length, wrong bytes |
| Cobra 427 FSB | 1,371,328 | `6529a98d` | 1,371,328 / `666d4daf` | Exact length, wrong bytes |

Both reset-0 runs returned `decode_result=0`, consumed all prepared input, and decoded 33 / 42 frames respectively. This proves only that libmspack accepted the candidate byte stream and emitted the requested amount of output; it does **not** prove that the stream was interpreted with the correct XMem codec semantics.

Controlled variants:

- Appending 16 zero bytes changed neither output CRC nor output size for either sample. Extra padding is not the cause of the CRC mismatch in this test.
- LZX DELTA mode failed on Alpental before producing output (`decode_result=11`, zero bytes).
- Reset interval 16 failed on both samples after exactly 16 frames (524,288 output bytes), with `WARNING; invalid reset interval detected during LZX decompression`. Alpental partial CRC32: `ed61a97c`; Cobra partial CRC32: `aa98d290`.
- The Cobra reset-16 run reported a negative Intel filesize and transform eligibility, but these fields are downstream decoder state after the stream became desynchronized. They are not evidence that Intel E8 processing is the root cause.

### Interpretation and next direction

libmspack's `reset_interval` resets the LZX decoder state at a frame boundary and warns if an LZX block still has bytes remaining. A 16-frame reset therefore cannot be assumed equivalent to an XMem 512 KiB compression partition. In these samples the reset warning and early termination show that this parameter is not a valid way to model the partition clue.

Do not spend further cycles on extra zero padding or reset interval 16 with this flattened-stream harness. The next investigation should compare the actual Microsoft PC XMem default-codec contract and a known-compatible implementation, including how XMem partitions/chunks are fed and how decoder state is managed. Keep the current harness diagnostic-only; do not integrate libmspack's internal API into Android runtime. Require exact output length **and** target BFF CRC32 for both samples before accepting a decoder path.


## Critical correction: preserve XMem block boundaries in the decoder callback

A source-level inspection of QuickBMS `src/compression/unmspack.c` shows that its non-Windows `appDecompressLZX_read()` callback does **not** expose the entire compressed payload as one flat byte stream. When the current XMem block is exhausted, the callback parses the next block header and limits each read to the compressed bytes remaining in that block:

- If the next byte is `0xFF`, it consumes a 5-byte header: 16-bit big-endian uncompressed block size, then 16-bit big-endian compressed block size.
- Otherwise it consumes a 2-byte big-endian compressed block size; the corresponding output block is conventionally 32 KiB.
- It returns bytes from only the current compressed block for that read call, then parses the next header when that block is exhausted.

This means the earlier `prepare_xmem_lzx_stream.py` + flat-input harness experiment changed more than just header removal: it also removed read-boundary behavior. The resulting CRC mismatch cannot be treated as a definitive rejection of libmspack's LZX algorithm.

The same QuickBMS wrapper calls:

```c
lzxd_init(&lzxSys, &src, &dst, WindowSize, 0,
          CompressionPartitionSize, UncompressedSize, 0);
```

Here the third numeric decoder argument after `WindowSize` is libmspack's **input buffer size**, not its reset interval. In the generic fallback, a zero/nonpositive `CompressionPartitionSize` is replaced with 256 KiB. The 512 KiB value mentioned in some other format references is not evidence that `reset_interval=16` should be used.

The project harness now has an additional `--input-framing xmem-blocks` mode. It reads the original extracted TYPE=2 payload, parses block headers lazily in the mspack read callback, and preserves block boundaries. The existing `raw` mode remains available for comparison. The next user-side test must use the original `.xmem` files, not the prepared `.lzx` files:

```sh
build/xmem_lzx_harness \
  --input "$HOME/storage/downloads/NFSSHIFT2U/alpental-sgb.xmem" \
  --output "$HOME/storage/downloads/NFSSHIFT2U/alpental-framed.bin" \
  --expected-size 1061564 \
  --window-bits 17 --reset-interval 0 --input-buffer 262144 \
  --mode regular --input-framing xmem-blocks --extra-zero-padding 16
```

Repeat for Cobra with its original `.xmem` input and expected size 1,371,328. Compare both CRCs to the BFF targets. Also run a no-extra-padding variant if the 16-byte-padding run fails. Preserve all previous outputs.

Primary source inspected: [QuickBMS unmspack.c](https://github.com/littlebigbug/quickbms/blob/master/src/compression/unmspack.c) (`appDecompressLZX_read`, `appDecompressLZX`) and [QuickBMS unz.c](https://github.com/littlebigbug/quickbms/blob/master/src/unz.c) (`unxmemlzx`). QuickBMS is GPL-2.0; this project uses only the observed format/behavior as a reference and does not copy its source code.


## Re-audit of user-supplied raw samples (2026-12-16)

The two attached raw files were parsed independently from byte offset 0 through EOF. The correct extended-block layout is a five-byte header, followed by the declared compressed payload, followed by a five-byte trailer. An earlier inspection mistakenly read the first five bytes *after the header* as the trailer; those bytes are actually the beginning of the compressed payload. That mistaken interpretation is withdrawn.

| Sample | Input bytes | Blocks | Declared output | Final compressed payload | Final trailer |
|---|---:|---:|---:|---:|---|
| Alpental SGB | 212,732 | 33 | 1,061,564 | 1,968 bytes | `0000000000` |
| AC Cobra 427 FSB | 1,010,178 | 42 | 1,371,328 | 18,534 bytes | `0000000000` |

Both files are consumed exactly by the candidate framing parser, including the final five-byte zero trailer. The five-byte trailer is preserved as framing metadata by the Go validator and is not passed to the LZX decoder. The earlier non-zero values `4c71c8841d` and `f38156bb02` are compressed payload prefixes, not trailers.

**Historical note:** this 2026-12-16 statement used the wrong CRC scope and is superseded by the 2026-12-17 findings below. BFF index CRCs cover stored compressed input, not decoded output.


## Full seven-archive byte-for-byte validation (2026-12-17)

This section supersedes earlier two-sample-only acceptance statements and any comparison of decoded-output CRCs directly against BFF index CRCs.

## Result

**4,120 / 4,120 XMem entries byte-identical.**

The repository Go decoder (Go 1.26.12, pinned MIT go-lzx v1.0.0, 17-bit LZX window, Intel/E8 disabled) decoded every type-2 entry. Each output was compared byte-for-byte against a separately built OpenAssetTools LZX reference at commit e1e410b13757eaf7eb5fa8fce69d08928da4bab1.

| Archive | XMem entries | Blocks compared | Output bytes | Ordered output digest |
|---|---:|---:|---:|---|
| AC_Cobra_427.bff | 129 | 403 | 10,364,986 | 210b35e5b1e007253e70368d257762df6caf091b7b62176aa27cc9cdfbcfb365 |
| AUDIOMOVIES.bff | 33 | 90 | 2,400,888 | 37e71637c1059cdfa8bd6c1f7a2ab43858007361edcf77e95c21a34787520113 |
| Alpental.bff | 1,023 | 1,143 | 10,277,269 | e812b915ccb723fff54178d6c8c240907884f9da9e67d00a4da22315b3677db0 |
| MenuSetup.bff | 31 | 170 | 4,800,469 | 8a5d29768833f41f4e014d96f47481f940836dde3a0fb5393bbd100e0e3994b9 |
| MenuTextures.bff | 48 | 810 | 25,355,901 | b76fe75dbfaa8a5ea8cadc9637aba7aec66cbc2c4769aceb62a81018fb260868 |
| Menu_Background.bff | 27 | 315 | 9,553,216 | 7034e04a0443e7a33ffc9327ca180c66be9b98d4c859b05ee7f3607bc88eb948 |
| Shaders.bff | 2,829 | 3,460 | 66,027,728 | a53485fa060392017959b2865dd688a8c5299e82cc7c9b075c63dc995b66f950 |
| **Total** | **4,120** | **6,391** | **128,780,457** | — |

**Failures:** zero. For every entry, the Go CLI verified the BFF index's complemented IEEE CRC32 against the complete stored compressed XMem entry; both decoders reported the same block count; both outputs had the BFF-declared size; and the complete output byte arrays were identical.

The per-archive ordered digest is computed in BFF entry-index order by updating SHA-256 with each XMem entry's little-endian 32-bit entry index, little-endian 32-bit decoded length, and complete decoded output bytes. It is a reproducibility fingerprint, not a checksum stored in the BFF.

## Decoder independence and method

The project decoder uses the pinned MIT go-lzx ChunkDecoder. The reference uses OpenAssetTools' separately implemented LZX decoder, with one persistent LZX state per entry and a fresh bit reader for each XMem payload. The reference source and GPL-2.0-or-later license were kept outside the repository; no OpenAssetTools source or binary is vendored.

The local comparison process extracted each raw type-2 payload from the supplied BFF, ran both decoders with the BFF-declared output size, and compared the resulting files. The Go CLI also received the BFF stored CRC value as its expected input CRC. No input archive or decoded asset was uploaded to GitHub or committed.

## CRC scope correction

The BFF index CRC is the one's complement of IEEE CRC32 over the complete stored compressed XMem entry. It is not the CRC32 of the decompressed output. Earlier experiments that compared decoded-output CRCs directly with BFF index CRC values used the wrong checksum scope; those apparent CRC mismatches do not indicate decoder failure. The separate stored-input CRC check and independent byte-for-byte output comparison are the correct validation layers.

## Limits and next gate

This establishes byte-for-byte compatibility for all type-2 XMem entries in these seven supplied v3 archives. It does not prove compatibility with other BFF versions, flags, platforms, game editions, or unprovided archives; support for type-1 zlib/type-3 Oodle entries; or Android-native decoder integration and game runtime compatibility.

The next asset gate is additional archive/build coverage and a decision on how to integrate a compatible decoder into the Android runtime without importing the GPL reference implementation.

