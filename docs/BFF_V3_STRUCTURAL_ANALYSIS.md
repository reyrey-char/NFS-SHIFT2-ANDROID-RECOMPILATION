# BFF version-3 structural analysis

Status: metadata parser implemented and validated against two supplied PC samples. No assets have been extracted or decompressed.

## Source format evidence

The public QuickBMS script at https://aluigi.altervista.org/bms/nfsshift.bms lists Need for Speed: Shift and Shift 2. Its entry loop reads:
- 0x2A-byte index records containing a 64-bit data offset, compressed and uncompressed sizes, compression type, CRC, and extension code;
- corresponding 0x10-byte name-reference records containing an absolute name offset;
- a length-prefixed name at that absolute offset.

The script supports stored, zlib, XMem, and Oodle compression branches.

## Direct sample validation

The parser was run against the exact local samples AC_Cobra_427.bff and Alpental.bff. The current parser also emits per-archive payload layout statistics and rejects payload ranges that overlap the parsed metadata region.

| Field | AC_Cobra_427 | Alpental |
|---|---:|---:|
| File size | 5,630,062 | 5,184,378 |
| Signature bytes | 20 4B 41 50 | 20 4B 41 50 |
| Version low byte | 3 | 3 |
| Byte order observed | Little-endian | Little-endian |
| Entry count | 131 | 1,023 |
| Index size | 5,502 (0x157E) | 42,966 (0xA7D6) |
| Name region size | 8,282 | 61,818 |
| Stored entries | 2 | 0 |
| XMem entries | 129 | 1,023 |

Consistency checks passed on both samples:
- index_size equals file_count multiplied by 0x2A;
- all name-reference offsets and length-prefixed names stay inside the name region;
- every data offset plus compressed size stays within the source file;
- extracted names and extension codes are readable and consistent with asset references.

## Payload range validation

The parser reports payload range count, 16-byte alignment count, overlaps, minimum offset, maximum end, and whether the final payload ends at EOF. It rejects payloads overlapping the parsed header/index/name metadata. Alignment and overlap remain observations, not universal assumptions about all BFF variants.

## Tool

scripts/inspect_bff_v3.py parses the observed version-3 little-endian metadata variant and writes JSON.

Example:
python3 scripts/inspect_bff_v3.py /path/to/Pakfiles --output bff-v3-report.json

Tests use a synthetic archive fixture and cover valid metadata, index-size mismatch, out-of-bounds data and name offsets, unsupported versions/flags, and CLI JSON output.

## Remaining work

- Re-run against AUDIOMOVIES.bff; that binary was not mounted in the current analysis runtime.
- Payload range statistics (overlap/alignment/EOF) are emitted by the parser; broader variants still need validation.
- Implement and independently validate XMem decompression before extraction.
- Decode MEB/BMT and track-specific asset formats only after the archive layer is stable.

Compression type 2 is identified as XMem by the QuickBMS script. This parser records compression types but does not decompress payloads or verify CRCs.


## Full payload layout observations

A second direct pass over every entry in both supplied samples found:

| Check | AC_Cobra_427 | Alpental |
|---|---:|---:|
| Entries inspected | 131 | 1,023 |
| Payload ranges overlapping | 0 | 0 |
| Payload offsets 16-byte aligned | 131/131 | 1,023/1,023 |
| Highest payload end | 5,630,062 | 5,184,378 |
| File size | 5,630,062 | 5,184,378 |

Thus, in these two samples, every payload range is bounded, non-overlapping, 16-byte aligned, and the final payload ends exactly at EOF. These are observed properties, not yet universal format requirements; the parser reports metadata and does not reject future variants solely for violating alignment or overlap assumptions.

See [XMem decompression research](XMEM_DECOMPRESSION_RESEARCH.md) for the TYPE=2 decoding path and its platform/licensing constraints.
