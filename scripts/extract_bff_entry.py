#!/usr/bin/env python3
"""Extract one stored or raw XMem entry from an observed BFF v3 archive."""
from __future__ import annotations
import argparse
import zlib
from pathlib import Path
try:
    from .inspect_bff_v3 import BFFError, inspect_bytes
except ImportError:  # Direct execution: python scripts/extract_bff_entry.py
    from inspect_bff_v3 import BFFError, inspect_bytes


def extract_entry(source: Path, entry_name: str, output: Path) -> dict:
    data = source.read_bytes()
    report = inspect_bytes(data, str(source))
    matches = [entry for entry in report["entries"] if entry["name"] == entry_name]
    if len(matches) != 1:
        raise BFFError(f"expected exactly one entry named {entry_name!r}, found {len(matches)}")
    entry = matches[0]
    compression = entry["compression"]
    if compression not in {"stored", "xmem"}:
        raise BFFError(
            f"entry compression is {compression}; only stored and xmem are supported"
        )
    if output.resolve() == source.resolve():
        raise BFFError("output path must not overwrite the source archive")

    start = entry["offset"]
    end = start + entry["compressed_size"]
    if start < 0 or end > len(data):
        raise BFFError("entry payload range is outside the archive")
    payload = data[start:end]

    actual_crc = (~zlib.crc32(payload)) & 0xFFFFFFFF
    expected_crc = int(entry["crc32"], 16)
    if actual_crc != expected_crc:
        raise BFFError(
            f"stored payload CRC32 mismatch: index {expected_crc:08x}, "
            f"computed {actual_crc:08x}"
        )

    if compression == "stored" and entry["compressed_size"] != entry["uncompressed_size"]:
        raise BFFError(
            "stored entry size mismatch: compressed and uncompressed sizes differ"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(payload)
    is_stored = compression == "stored"
    return {
        "entry": entry["name"],
        "compression": compression,
        "compressed_size": entry["compressed_size"],
        "uncompressed_size": entry["uncompressed_size"],
        "stored_crc32_verified": True,
        "output_size": len(payload),
        "output": str(output),
        "decoded": is_stored,
        "raw_payload_extracted": not is_stored,
        "decompressed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("entry_name", help="Exact internal BFF entry name")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        import json
        print(json.dumps(extract_entry(args.archive, args.entry_name, args.output), indent=2))
    except (OSError, BFFError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
