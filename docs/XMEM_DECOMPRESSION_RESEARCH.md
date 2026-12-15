# XMem decompression research for Shift 2 BFF

**Status:** source-path analysis only. No XMem payload has been decoded yet.

## What the Shift-family extraction script does

The public [nfsshift.bms](https://aluigi.altervista.org/bms/nfsshift.bms) script explicitly lists Need for Speed: Shift 2. For each BFF entry it reads:
- `OFFSET`: 64-bit payload offset;
- `ZSIZE`: compressed payload size;
- `SIZE`: expected uncompressed size;
- `TYPE`: compression selector.

For `TYPE == 2`, the script selects `XMemDecompress` and calls the equivalent of:
```text
clog NAME OFFSET ZSIZE SIZE
```
The observed PC samples have `X12d == 0`, so the script's X12d encryption adjustment is not enabled for these files.

## QuickBMS implementation findings

The public QuickBMS source repository identifies itself as GPL-2.0. Its `unz.c` contains `unxmemlzx`. The generic/raw XMem path:
- creates an XMem decompression context using the default codec and no explicit codec parameters (unless an optional dictionary/parameter string is supplied);
- passes the expected output buffer size to `XMemDecompress`;
- adds `MYALLOC_ZEROES` (16 bytes) to the compressed input length, a compatibility workaround documented in the source;
- destroys the decompression context after the call.

Important platform limitation: in the inspected source revision, this generic XMem path is guarded by `WIN32`; the non-Windows branch reports that XMemDecompress is only implemented on Windows. Therefore, compiling QuickBMS or using libmspack's LZX decoder alone does not automatically provide a compatible Android decoder.

The same function also recognizes other XCompress wrapper headers (including LZX-native and decode-segment forms). Those are separate framing paths and must not be assumed to describe the raw TYPE=2 payloads in these BFF files.

## Direct payload observations

The smallest TYPE=2 entries in both supplied samples were inspected as raw bytes:
- AC Cobra sample: `vehicles\\ac_cobra_427\\ac_cobra_427_turbo.aud`, compressed size 254 bytes, expected output 915 bytes; payload begins `ff 03 93 00 f4 00 10 32...`.
- Alpental sample: `tracks\\alpental\\occluderheight03.meb`, compressed size 234 bytes, expected output 368 bytes; payload begins `ff 01 70 00 e0 00 10 01...`.

These prefixes are recorded as observations only. They have not been decoded or proven to be standalone LZX streams.

## Licensing and implementation decision

QuickBMS is GPL-2.0. Do not copy `unz.c` or port its implementation into the Android application without first deciding how the repository and distributed app will satisfy the applicable license obligations. Prefer evaluating a separately licensed, auditable implementation or a clean-room implementation against known-good decoded outputs.

## Decoder acceptance criteria

Before integrating a decoder:
1. Confirm the exact raw TYPE=2 stream framing used by these BFF payloads.
2. Establish the required LZX window/partition parameters and whether streams are independent per entry.
3. Add bounded input/output handling; never trust BFF sizes without caps and checked arithmetic.
4. Apply the 16-byte input padding only in a private padded buffer; never write beyond the source archive or mutate it.
5. Verify exact decompressed output length and CRC32 for multiple entries from both archives.
6. Test malformed/truncated streams and oversized output declarations.
7. Confirm the implementation license is compatible with the intended Android distribution.

## References

- [NFS Shift / Shift 2 BFF QuickBMS script](https://aluigi.altervista.org/bms/nfsshift.bms)
- [QuickBMS source repository](https://github.com/mistydemeo/quickbms)
- [QuickBMS XMem implementation](https://github.com/mistydemeo/quickbms/blob/master/unz.c)
- [XMemDecompress padding discussion](https://www.zenhax.com/viewtopic.php@t=15851.html)
