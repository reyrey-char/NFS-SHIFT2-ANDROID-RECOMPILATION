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

The PE scanner checks executable candidates with `.exe`, `.dll`, `.asi`, and `.ocx` extensions. For each file it records the path, byte size, SHA-256 digest, PE format, machine architecture, timestamp, image base, entry-point RVA, section metadata and permission flags, imported DLL/function names, delay-load DLL/function names, exported symbols, base-relocation summaries, TLS callback RVAs, and static hints for dynamic DLL-loading APIs. It also records ASCII and UTF-16LE DLL-name strings embedded in the image and flags names already present in the static import table. These are search leads only: a string does not prove that a module is loaded or used at runtime.

The report does not contain executable bytes, section contents, game assets, activation data, or extracted archives. Review the report before sharing it; paths may disclose local usernames or directory names. Keep the report local unless you intentionally remove private path information.

## BFF signature inventory

Run the separate signature-only scanner against the extracted installation directory:

```bash
python3 scripts/inspect_bff.py "/path/to/Shift 2 installation" --output shift2-bff-report.json
```

On Android, the same script can run in a Python environment that supports Python 3.10 or newer. It checks `.bff` files recursively and records only file paths, sizes, and the first four bytes. The signature `PAK ` is labeled as a Slightly Mad Studios BFF candidate, based on the public QuickBMS script for Shift 1 and Shift 2. The reversed byte sequence ` KAP` is recorded only as an unattributed candidate. The tool deliberately does not infer platform or endianness from four bytes. A signature match is not full archive validation. No archive index is parsed and no asset is extracted. Keep reports local because paths can disclose private directory names.

## Observed version-3 BFF metadata and raw entry extraction

For the observed little-endian v3 archive variant, use `scripts/inspect_bff_v3.py` to bounds-check the index, name references, payload ranges, compression types, and overlap layout without decompressing assets:

```bash
python3 scripts/inspect_bff_v3.py "/path/to/archive.bff" --output archive-report.json
```

Use `scripts/extract_bff_entry.py` only when a specific raw XMem entry is needed for offline decoder validation. It copies the stored compressed entry bytes; it does not decode them or verify the decoded output. The current v3 parser has been checked against seven supplied archives; see [the static inventory report](game-build-notes/shift2u-static-inventory.md).

## Limitations

- This is a first-pass PE header/import-table reader, not a disassembler or dependency tracer.
- Actual dynamically loaded DLL targets, packed code, and runtime-loaded middleware are not yet inventoried. Imports of APIs such as `LoadLibrary`, `LoadLibraryEx`, `GetProcAddress`, and `LdrLoadDll` are reported only as static hints; they do not identify the DLL names resolved at runtime. TLS directory metadata and static TLS callback RVAs are inventoried, but callback code is not disassembled or executed. Export names/ordinals and base-relocation block/type counts are inventoried, but relocation targets are not resolved. Delay-load descriptors using both RVA-based and legacy VA-based fields are recognized, but unusual or malformed descriptors may be rejected.
- An import list does not prove that every imported API is exercised during gameplay.
- The parser is defensive but should not be treated as a security boundary for hostile files.
- The BFF tool does not validate archive indexes, entry offsets, compression, checksums, or asset payloads; it does not unpack archives or extract game content.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
