# Local PC executable reconnaissance

This first tool provides a reproducible, metadata-only inventory for a legally obtained local PC installation. It is deliberately independent of Android and does not execute the game.

## Requirements

- Python 3.10 or newer.
- A PC game installation obtained lawfully.
- Keep the installation outside this Git repository.

## Run

From the repository root:

```bash
python3 scripts/inspect_pe.py "/path/to/Shift 2 installation" --output shift2-pe-report.json
```

On Windows PowerShell:

```powershell
py -3 scripts/inspect_pe.py "C:\Games\Shift 2" --output shift2-pe-report.json
```

The PE scanner checks executable candidates with `.exe`, `.dll`, `.asi`, and `.ocx` extensions. For each file it records the path, byte size, SHA-256 digest, PE format, machine architecture, timestamp, image base, entry-point RVA, section metadata, permission flags, and per-section Shannon entropy, imported DLL/function names, delay-load DLL/function names, exported symbols, base-relocation summaries, TLS callback RVAs, and static hints for dynamic DLL-loading APIs. It also records ASCII and UTF-16LE DLL-name strings embedded in the image and flags names already present in the static import table. These are search leads only: a string does not prove that a module is loaded or used at runtime.

The report does not contain executable bytes, section contents, game assets, activation data, or extracted archives. Review the report before sharing it; paths may disclose local usernames or directory names. Keep the report local unless you intentionally remove private path information.

## BFF signature inventory

Run the separate signature-only scanner against the extracted installation directory:

```bash
python3 scripts/inspect_bff.py "/path/to/Shift 2 installation" --output shift2-bff-report.json
```

On Android, the same script can run in a Python environment that supports Python 3.10 or newer. It checks `.bff` files recursively and records only file paths, sizes, and the first four bytes. The signature `PAK ` is labeled as a Slightly Mad Studios BFF candidate, based on the public QuickBMS script for Shift 1 and Shift 2. The reversed byte sequence ` KAP` is recorded only as an unattributed candidate. The tool deliberately does not infer platform or endianness from four bytes. A signature match is not full archive validation. No archive index is parsed and no asset is extracted. Keep reports local because paths can disclose private directory names.

## Protected executable entrypoint analysis

For the supplied PC build, disassemble from the PE entry-point VA (preferred image base + entry-point RVA), not from a linear sweep beginning at the section boundary. The first-pass disassembly found a runtime protection stub in both `SHIFT2U.exe` and `activation.x86.dll`. The stubs resolve APIs including `VirtualProtect`, request `PAGE_EXECUTE_READWRITE` (`0x40`) for large in-image ranges, run a 32-round XTEA-family stream transform, then restore the prior page protection. The main executable calls ordinal 1 from `activation.x86.dll`; that DLL's export directory identifies its internal module name as `protect.dll` and exposes two ordinal-only exports. Treat this as evidence of a runtime protection/activation layer, not identification of a particular DRM vendor. The precise main-executable key derivation and post-initialization memory image remain unresolved.

The new `entropy_bits_per_byte` field is a triage metric, not a packer verdict. Very high entropy in executable sections is consistent with encrypted/packed code, but must be combined with entrypoint and runtime evidence.

## Observed version-3 BFF metadata and raw entry extraction

For the observed little-endian v3 archive variant, use `scripts/inspect_bff_v3.py` to bounds-check the index, name references, payload ranges, compression types, and overlap layout without decompressing assets:

```bash
python3 scripts/inspect_bff_v3.py "/path/to/archive.bff" --output archive-report.json
```

Use `scripts/extract_bff_entry.py` for either a type-0 stored entry or a type-2 XMem entry. Stored entries are copied as their decoded payload after the declared sizes and complemented stored CRC32 are verified. XMem entries are copied as raw compressed bytes after the same stored-CRC check; they are not decompressed by this script. The separate Go XMem decoder has now been byte-compared with an independent reference across all 4,120 type-2 entries in the seven supplied BFF archives. Type-1 zlib and type-3 Oodle extraction remain unsupported until representative samples are validated. The current v3 parser has been checked against seven supplied archives; see [the static inventory report](game-build-notes/shift2u-static-inventory.md).

## Limitations

- This is a first-pass PE header/import-table reader, not a disassembler or dependency tracer.
- Actual dynamically loaded DLL targets, packed code, and runtime-loaded middleware are not yet inventoried. Imports of APIs such as `LoadLibrary`, `LoadLibraryEx`, `GetProcAddress`, and `LdrLoadDll` are reported only as static hints; they do not identify the DLL names resolved at runtime. TLS directory metadata and static TLS callback RVAs are inventoried, but callback code is not disassembled or executed. Export names/ordinals and base-relocation block/type counts are inventoried, but relocation targets are not resolved. Delay-load descriptors using both RVA-based and legacy VA-based fields are recognized, but unusual or malformed descriptors may be rejected.
- An import list does not prove that every imported API is exercised during gameplay.
- The parser is defensive but should not be treated as a security boundary for hostile files.
- `inspect_bff.py` remains signature-only; `inspect_bff_v3.py` validates metadata bounds and payload layout but does not decompress assets. `extract_bff_entry.py` extracts type-0 stored and raw type-2 XMem entries with size/CRC checks. Type-1 zlib/type-3 Oodle decoding and non-v3 archive variants remain unsupported.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
