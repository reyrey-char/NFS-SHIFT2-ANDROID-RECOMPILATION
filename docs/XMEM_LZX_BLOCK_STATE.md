# XMem/LZX block-state investigation

**Status:** source-level diagnosis established; implementation and BFF CRC validation still pending.

## Executive finding

The existing diagnostic harness preserves XMem compressed-payload read boundaries, but it still presents all payloads to libmspack as one continuous LZX bitstream. That is not equivalent to the per-XMem-block decoder lifecycle used by the NFS/Shift-family reference implementation inspected here.

The strongest current explanation for the exact-size / wrong-CRC result is therefore **bit-reader state crossing XMem block boundaries**. This is a source-backed diagnosis, not yet a proven CRC fix; the next implementation must be validated against both known BFF CRCs before it is accepted.

## Evidence

### 1. BFF entries are raw XMem streams

The public Shift-family `nfsshift.bms` script classifies BFF entry type 2 as `XMemDecompress` and passes the compressed entry range and declared output size to that decoder. This is not the outer `XCOMPRESS_FILE_IDENTIFIER_LZXNATIVE` container format.

Reference: [nfsshift.bms](https://github.com/ermo/s2u_ucp/blob/master/nfsshift.bms).

### 2. XMem framing

The OpenAssetTools XMem decoder parses:
- short header: two-byte big-endian compressed size; output size is 0x8000;
- extended header: `FF`, two-byte big-endian output size, then two-byte big-endian compressed size;
- after an extended block's compressed payload, it skips a five-byte suffix (the source itself notes that the reason is not fully understood).

It validates compressed and output bounds before calling the LZX routine.

Reference: [OpenAssetTools XMemDecompress.cpp](https://git.alterware.dev/zone/OpenAssetTools/src/commit/0c2f5714193c01e43991ff43c62270c55be36d18/src/XMemCompress/XMemDecompress.cpp).

The supplied Alpental and Cobra samples each have one final extended block and five trailing zero bytes. The current harness consumes only two of those five bytes as a zero-length short-header terminator, leaving three bytes unconsumed. This does not explain the current CRC mismatch by itself because it occurs after the final payload, but it confirms that the framing implementation is not yet exact.

### 3. Decoder lifecycle is the key difference

OpenAssetTools creates one LZX state for the XMem context, then invokes its block decoder separately for every XMem block. Its LZX routine initializes a fresh bit buffer at the start of each invocation while retaining the context's LZX history/state between invocations (window, recent offsets, current LZX block/tree state and Intel transform state).

References:
- [OpenAssetTools XMemDecompress.cpp](https://git.alterware.dev/zone/OpenAssetTools/src/commit/0c2f5714193c01e43991ff43c62270c55be36d18/src/XMemCompress/XMemDecompress.cpp)
- [OpenAssetTools LZX implementation](https://git.alterware.dev/zone/OpenAssetTools/src/commit/0c2f5714193c01e43991ff43c62270c55be36d18/thirdparty/lzx/lzx.c)

By contrast, the current harness calls `lzxd_decompress()` once for the entire declared output. The libmspack bit-reader stores and restores `bit_buffer` and `bits_left` across input refills. Returning a short read at an XMem boundary preserves the byte boundary, but it does **not** discard the old block's residual bits. Thus the current `xmem-blocks` mode is not a per-block bitstream reset.

This explains why:
- all 33 / 42 block headers can be parsed;
- declared output totals can match exactly;
- the decoder can report success and emit the expected byte count;
- the byte contents can nevertheless differ from the reference output.

### 4. Why reset interval 1 is not the fix

Do not run the previously suggested `--reset-interval 1` experiment.

In libmspack, reset intervals are LZX-frame resets, not the XMem per-block bit-reader boundary described above. The reset path calls `lzxd_reset_state()`, which resets recent offsets, header state, current LZX block state and Huffman code lengths. That is broader than clearing only the bit reader, so it is not semantically equivalent to the reference XMem block call pattern.

References:
- [libmspack lzxd.c](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzxd.c)
- [libmspack lzx.h](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/lzx.h)
- [libmspack readbits.h](https://github.com/kyz/libmspack/blob/master/libmspack/mspack/readbits.h)

The 256 KiB versus 512 KiB input-buffer tests were also correctly uninformative: they do not change the bit-reader lifecycle.

## Current measured baseline

| Sample | XMem blocks | Declared output total | Actual output | Current CRC | BFF CRC |
|---|---:|---:|---:|---|---|
| Alpental SGB | 33 | 1,061,564 | 1,061,564 | `1522755a` | `cbcbbd42` |
| Cobra 427 FSB | 42 | 1,371,328 | 1,371,328 | `666d4daf` | `6529a98d` |

The results above were obtained with window bits 17, reset interval 0, input framing `xmem-blocks`, 16 zero padding bytes, and both 256 KiB and 512 KiB input buffers. Both buffer sizes produced identical output CRCs.

## Implementation direction

The next decoder adapter must:

1. Parse every XMem block into an explicit record: compressed payload offset/length, declared output length, and any post-payload suffix.
2. Create one LZX context per XMem entry.
3. Start a fresh bit-reader at each XMem block boundary while preserving the LZX context state required across blocks.
4. Enforce exact per-block input/output bounds and verify the final total against the BFF metadata.
5. Handle the five-byte extended-block suffix explicitly rather than treating part of it as a zero-length terminator.
6. Verify both known BFF CRC32 values before marking the decoder compatible.

Do not emulate this with libmspack `reset_interval=1`: that resets too much state. A narrowly scoped libmspack adaptation may be possible, but its internal `lzxd_*` interface is not the stable public API. Review the LGPL terms and the library's additional source-inclusion conditions before selecting that integration route.

## Alternative implementation and licensing notes

The OpenAssetTools LZX implementation inspected above identifies itself as modified Wine/cabextract code under GPL-2.0-or-later. It is useful as a behavioral reference, but its source must not be copied into this project without an explicit compatible licensing decision.

Reference: [OpenAssetTools LZX source](https://git.alterware.dev/zone/OpenAssetTools/src/commit/0c2f5714193c01e43991ff43c62270c55be36d18/thirdparty/lzx/lzx.c).

Xenia has a BSD-licensed wrapper around libmspack, but the wrapper shown in its source handles a single LZX stream and does not establish the required XMem per-block bit-reader lifecycle. It is not, by itself, a solution to this mismatch.

Reference: [Xenia lzx.cc](https://github.com/xenia-project/xenia/blob/95a5c3ee250f80c3b9d139658649d9ffb6db3eec/src/xenia/cpu/lzx.cc).

## What is not established yet

- The per-block bit-reader lifecycle is the strongest source-backed root-cause hypothesis, but the project has not yet implemented it or reproduced the target CRCs.
- The precise reason for the five-byte extended-block suffix remains undocumented in the inspected source.
- No proprietary game data or extracted payloads are included in this repository.
- No runtime/Android integration decision has been made.
