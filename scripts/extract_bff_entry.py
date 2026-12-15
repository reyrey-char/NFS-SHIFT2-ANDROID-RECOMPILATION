#!/usr/bin/env python3
"""Extract one raw compressed entry from an observed BFF v3 archive; no decoding."""
from __future__ import annotations
import argparse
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
    if entry["compression"] != "xmem":
        raise BFFError(f"entry compression is {entry['compression']}, not xmem")
    if output.resolve() == source.resolve():
        raise BFFError("output path must not overwrite the source archive")
    start, end = entry["offset"], entry["offset"] + entry["compressed_size"]
    if start < 0 or end > len(data):
        raise BFFError("entry payload range is outside the archive")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data[start:end])
    return {"entry": entry["name"], "compressed_size": entry["compressed_size"],
            "uncompressed_size": entry["uncompressed_size"], "crc32": entry["crc32"],
            "output": str(output), "raw_payload_extracted": True, "decompressed": False}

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
