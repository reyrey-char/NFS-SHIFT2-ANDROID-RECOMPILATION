#!/usr/bin/env python3
"""Identify known Need for Speed BFF magic values without parsing or extracting archives."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PC_BFF_MAGIC = b" KAP"
XBOX360_BFF_MAGIC = b"PAK "
MAGIC_LABELS = {
    PC_BFF_MAGIC: "pc_little_endian_candidate",
    XBOX360_BFF_MAGIC: "xbox360_big_endian_candidate",
}


def inspect_file(path: Path) -> dict[str, Any]:
    size = path.stat().st_size
    with path.open("rb") as stream:
        prefix = stream.read(4)

    label = MAGIC_LABELS.get(prefix, "unknown")
    return {
        "path": str(path),
        "size_bytes": size,
        "magic_hex": prefix.hex(),
        "magic_ascii": prefix.decode("ascii", errors="replace"),
        "classification": label,
        "confidence": "signature_only" if label != "unknown" else "unrecognized",
        "archive_index_parsed": False,
        "assets_extracted": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="one file or a directory containing BFF archives")
    parser.add_argument("--output", type=Path, help="write JSON report here (default: stdout)")
    args = parser.parse_args()
    if not args.path.exists():
        parser.error(f"path does not exist: {args.path}")

    if args.path.is_file():
        candidates = [args.path]
    else:
        candidates = sorted(
            item for item in args.path.rglob("*")
            if item.is_file() and item.suffix.lower() == ".bff"
        )

    report = {
        "schema_version": 1,
        "scope": "bff_signature_metadata_only_no_archive_parsing",
        "files_scanned": len(candidates),
        "results": [inspect_file(path) for path in candidates],
        "limitations": [
            "A matching four-byte signature is only a format lead, not full validation.",
            "No archive index, entry offsets, compression, checksums, or asset contents are parsed.",
            "Unknown signatures may belong to another BFF variant or a different container format.",
        ],
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
