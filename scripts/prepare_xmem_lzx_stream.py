#!/usr/bin/env python3
"""Prepare a candidate raw LZX stream by stripping XMem block-size headers.

This utility does NOT decompress LZX or prove that the candidate framing is correct.
All bytes after the final framed block are preserved verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from .inspect_xmem_blocks import XMemBlockError, inspect_blocks
except ImportError:  # Direct script execution.
    from inspect_xmem_blocks import XMemBlockError, inspect_blocks


def prepare_stream(data: bytes, expected_output_size: int) -> tuple[bytes, dict]:
    parsed = inspect_blocks(data, expected_output_size)
    payload = b"".join(
        data[block["payload_offset"]:block["payload_end"]]
        for block in parsed["blocks"]
    )
    suffix = data[parsed["framed_bytes_consumed"]:]
    stream = payload + suffix
    report = {
        "schema_version": 1,
        "operation": "strip_candidate_xmem_block_headers",
        "warning": "Prepared candidate input only; no LZX decompression or CRC verification performed.",
        "input_size": len(data),
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "expected_output_size": expected_output_size,
        "declared_output_size": parsed["declared_output_size"],
        "block_count": parsed["block_count"],
        "blocks": parsed["blocks"],
        "framed_bytes_consumed": parsed["framed_bytes_consumed"],
        "trailing_bytes": len(suffix),
        "trailing_bytes_hex": suffix.hex(),
        "trailing_bytes_preserved": True,
        "prepared_stream_size": len(stream),
        "prepared_stream_sha256": hashlib.sha256(stream).hexdigest(),
        "decompressed": False,
        "crc_verified": False,
    }
    return stream, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Extracted TYPE=2 XMem payload")
    parser.add_argument("--expected-size", type=int, required=True, help="BFF entry uncompressed size")
    parser.add_argument("--output", type=Path, required=True, help="Prepared compressed stream output")
    parser.add_argument("--report", type=Path, help="Optional JSON report path")
    args = parser.parse_args()

    try:
        source = args.input.resolve(strict=True)
        destination = args.output.resolve()
        report_path = args.report.resolve() if args.report else None
        if source == destination:
            parser.error("output path must differ from input path")
        if report_path is not None and report_path in {source, destination}:
            parser.error("report path must differ from input and output paths")

        stream, report = prepare_stream(source.read_bytes(), args.expected_size)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(stream)
        if report_path is not None:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
    except (OSError, XMemBlockError) as exc:
        parser.error(str(exc))

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
