#!/usr/bin/env python3
"""Read-only metadata parser for the observed version-3 Slightly Mad Studios BFF variant."""
from __future__ import annotations
import argparse, hashlib, json, struct
from pathlib import Path
from typing import Any

HEADER_OFFSET, HEADER_SIZE, NAME_RECORD_SIZE = 0x130, 0x2A, 0x10
TYPE_NAMES = {0: "stored", 1: "zlib", 2: "xmem", 3: "oodle"}

class BFFError(ValueError):
    """Malformed or unsupported BFF metadata."""

def _u32(data: bytes, offset: int, label: str) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise BFFError(f"{label} is outside the file")
    return struct.unpack_from("<I", data, offset)[0]

def _u64(data: bytes, offset: int, label: str) -> int:
    if offset < 0 or offset + 8 > len(data):
        raise BFFError(f"{label} is outside the file")
    return struct.unpack_from("<Q", data, offset)[0]

def inspect_bytes(data: bytes, source: str = "<memory>") -> dict[str, Any]:
    if len(data) < HEADER_OFFSET:
        raise BFFError("file is too short for the BFF header")
    signature = data[:4]
    if signature != b" KAP":
        raise BFFError(f"unrecognized signature {signature.hex()}")
    version = _u32(data, 4, "version") & 0xFF
    if version != 3:
        raise BFFError(f"unsupported BFF version {version}; only observed v3 is parsed")
    file_count = _u32(data, 8, "file count")
    index_size = _u32(data, 0x118, "index size")
    names_field = _u32(data, 0x120, "names size")
    if len(data) <= 0x12D:
        raise BFFError("file is too short for the 0x12d format flag")
    flag = data[0x12D]
    if flag != 0:
        raise BFFError(f"unsupported format flag 0x{flag:02x}; observed samples use 0")
    if index_size != file_count * HEADER_SIZE:
        raise BFFError(f"index size mismatch: header says {index_size}, expected {file_count * HEADER_SIZE}")
    if HEADER_OFFSET + index_size > len(data):
        raise BFFError("index table extends beyond end of file")
    if names_field < 0x308:
        raise BFFError("names size field is smaller than 0x308 adjustment")
    names_size = names_field - 0x308
    names_base = 0x438 + index_size
    names_end = names_base + names_size
    if names_end > len(data):
        raise BFFError("names region extends beyond end of file")
    if file_count * NAME_RECORD_SIZE > names_size:
        raise BFFError("name-reference table exceeds names region")

    entries, counts, ranges = [], {}, []
    for i in range(file_count):
        pos = HEADER_OFFSET + i * HEADER_SIZE
        offset = _u64(data, pos + 8, f"entry {i} data offset")
        packed = _u32(data, pos + 16, f"entry {i} compressed size")
        unpacked = _u32(data, pos + 20, f"entry {i} uncompressed size")
        kind = data[pos + 32]
        crc = _u32(data, pos + 34, f"entry {i} CRC32")
        ext = data[pos + 38:pos + 42].split(b"\0", 1)[0].decode("ascii", errors="replace")
        if kind not in TYPE_NAMES:
            raise BFFError(f"entry {i} has unsupported compression type {kind}")
        if offset < names_end:
            raise BFFError(f"entry {i} payload overlaps the header/index/name metadata")
        if offset > len(data) or packed > len(data) - offset:
            raise BFFError(f"entry {i} data range exceeds file bounds")
        if packed:
            ranges.append((offset, offset + packed, i))
        name_record = names_base + i * NAME_RECORD_SIZE
        name_offset = _u64(data, name_record, f"entry {i} name offset")
        if name_offset < names_base or name_offset >= names_end:
            raise BFFError(f"entry {i} name offset is outside names region")
        length = data[name_offset]
        if name_offset + 1 + length > names_end:
            raise BFFError(f"entry {i} name exceeds names region")
        name = data[name_offset + 1:name_offset + 1 + length].decode("utf-8", errors="replace")
        if not name:
            raise BFFError(f"entry {i} has an empty name")
        compression = TYPE_NAMES[kind]
        counts[compression] = counts.get(compression, 0) + 1
        entries.append({"index": i, "name": name, "offset": offset,
            "compressed_size": packed, "uncompressed_size": unpacked,
            "compression_type": kind, "compression": compression,
            "crc32": f"{crc:08x}", "extension": ext, "data_in_bounds": True})
    ordered_ranges = sorted(ranges)
    overlap_pairs = []
    furthest_end, furthest_index = -1, None
    for start, end, index in ordered_ranges:
        if start < furthest_end:
            overlap_pairs.append({"entry": index, "overlaps_entry": furthest_index})
        if end > furthest_end:
            furthest_end, furthest_index = end, index
    payload_layout = {
        "nonempty_payload_count": len(ranges),
        "aligned_16_byte_count": sum(start % 16 == 0 for start, _, _ in ranges),
        "overlap_count": len(overlap_pairs),
        "overlaps": overlap_pairs,
        "minimum_payload_offset": min((start for start, _, _ in ranges), default=None),
        "maximum_payload_end": max((end for _, end, _ in ranges), default=None),
        "last_payload_ends_at_eof": bool(ranges) and max(end for _, end, _ in ranges) == len(data),
    }
    return {"schema_version": 1, "source": source, "file_size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "signature_hex": signature.hex(),
        "signature_ascii": signature.decode("ascii", errors="replace"),
        "byte_order": "little", "version": version, "format_flag_0x12d": flag,
        "file_count": file_count, "index_offset": HEADER_OFFSET, "index_size": index_size,
        "names_offset": names_base, "names_size": names_size, "compression_counts": counts, "payload_layout": payload_layout,
        "entries": entries, "metadata_validated": True, "assets_extracted": False,
        "limitations": ["Only observed version-3 little-endian archives with flag 0 are supported.",
            "No payload decompression is performed; XMem/Oodle codecs are not implemented.",
            "CRC values are recorded but not verified.", "MEB/BMT/DDS and track assets are not decoded."]}

def inspect_file(path: Path) -> dict[str, Any]:
    return inspect_bytes(path.read_bytes(), str(path))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="BFF file or directory")
    parser.add_argument("--output", type=Path, help="JSON report path (default: stdout)")
    args = parser.parse_args()
    if not args.path.exists():
        parser.error(f"path does not exist: {args.path}")
    paths = [args.path] if args.path.is_file() else sorted(
        p for p in args.path.rglob("*") if p.is_file() and p.suffix.lower() == ".bff")
    results, errors = [], []
    for path in paths:
        try:
            results.append(inspect_file(path))
        except (OSError, BFFError) as exc:
            errors.append({"path": str(path), "error": str(exc)})
    report = {"schema_version": 1, "scope": "bff_v3_metadata_only_no_asset_extraction",
        "files_scanned": len(paths), "valid_files": len(results), "errors": errors, "results": results}
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
