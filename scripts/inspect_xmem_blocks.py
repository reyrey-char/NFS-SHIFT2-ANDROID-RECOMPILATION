#!/usr/bin/env python3
"""Inspect candidate XMem/LZX block framing without decompressing payloads."""
from __future__ import annotations
import argparse, json
from pathlib import Path

class XMemBlockError(ValueError):
    """Malformed or inconsistent XMem block framing."""

def inspect_blocks(data: bytes, expected_output_size: int) -> dict:
    if expected_output_size <= 0:
        raise XMemBlockError("expected output size must be positive")
    pos, output_total, blocks = 0, 0, []
    while output_total < expected_output_size:
        if pos >= len(data):
            raise XMemBlockError("input ended before declared output size was covered")
        header_offset = pos
        if data[pos] == 0xFF:
            if len(data) - pos < 5:
                raise XMemBlockError(f"truncated extended block header at offset {pos}")
            output_size = int.from_bytes(data[pos + 1:pos + 3], "big")
            compressed_size = int.from_bytes(data[pos + 3:pos + 5], "big")
            header_size = 5
            header_kind = "extended_ff"
        else:
            if len(data) - pos < 2:
                raise XMemBlockError(f"truncated short block header at offset {pos}")
            output_size = 0x8000
            compressed_size = int.from_bytes(data[pos:pos + 2], "big")
            header_size = 2
            header_kind = "short_32k"
        if output_size <= 0 or compressed_size <= 0:
            raise XMemBlockError(f"zero-sized block at offset {header_offset}")
        if output_size > expected_output_size - output_total:
            raise XMemBlockError(f"block at offset {header_offset} exceeds remaining expected output")
        payload_start = pos + header_size
        payload_end = payload_start + compressed_size
        if payload_end > len(data):
            raise XMemBlockError(f"compressed block at offset {header_offset} exceeds input bounds")
        blocks.append({"index": len(blocks), "header_offset": header_offset,
            "header_kind": header_kind, "header_size": header_size,
            "compressed_size": compressed_size, "uncompressed_size": output_size,
            "payload_offset": payload_start, "payload_end": payload_end})
        pos = payload_end
        output_total += output_size
    return {"schema_version": 1, "format_hypothesis": "XMem LZX block framing reference",
        "input_size": len(data), "expected_output_size": expected_output_size,
        "declared_output_size": output_total, "block_count": len(blocks), "blocks": blocks,
        "framed_bytes_consumed": pos, "trailing_bytes": len(data) - pos,
        "trailing_bytes_hex": data[pos:].hex(), "framing_valid": output_total == expected_output_size,
        "decompressed": False, "crc_verified": False}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Raw compressed payload extracted from a BFF entry")
    parser.add_argument("--expected-size", type=int, required=True, help="BFF entry uncompressed size")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    try:
        result = inspect_blocks(args.path.read_bytes(), args.expected_size)
    except (OSError, XMemBlockError) as exc:
        parser.error(str(exc))
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
