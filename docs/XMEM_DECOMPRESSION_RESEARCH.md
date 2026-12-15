# XMem decompression research for Shift 2 BFF

**Status:** source-path analysis only. No XMem payload has been decoded yet.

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
6. Verify exact decompressed output length and CRC32 for multiple entries from both archives.
7. Test malformed/truncated streams and oversized output declarations.
8. Confirm dependency licensing is compatible with the Android distribution.

## References

- [NFS Shift / Shift 2 BFF QuickBMS script](https://aluigi.altervista.org/bms/nfsshift.bms)
- [QuickBMS source and XMem implementation](https://github.com/mistydemeo/quickbms/blob/master/unz.c)
- [Unleashed Recomp Android LZX utility](https://github.com/sansnope/unleashedrecomp-android/blob/f65c40ba2788ebd7318361670bcbb82cfdef6ae8/tools/x_decompress/x_decompress.cpp)
- [XMemDecompress padding discussion](https://www.zenhax.com/viewtopic.php@t=15851.html)
