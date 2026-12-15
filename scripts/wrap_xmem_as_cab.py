#!/usr/bin/env python3
"""Wrap candidate XMem/LZX blocks in a synthetic Microsoft CAB for public decoder testing.

This does not decompress data or prove XMem and CAB LZX bitstreams are compatible.
The CAB is only a test adapter for cabextract/libmspack's public CAB interface.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

try:
    from .inspect_xmem_blocks import XMemBlockError, inspect_blocks
except ImportError:  # Direct script execution.
    from inspect_xmem_blocks import XMemBlockError, inspect_blocks

CAB_HEADER_SIZE = 36
CAB_FOLDER_SIZE = 8
CAB_MAX_U16 = 0xFFFF
CAB_MAX_U32 = 0xFFFFFFFF


def build_cab(
    data: bytes,
    expected_output_size: int,
    window_bits: int = 17,
    member_name: str = "payload.bin",
    extra_zero_padding: int = 0,
) -> tuple[bytes, dict]:
    if not 15 <= window_bits <= 21:
        raise ValueError("LZX window bits must be between 15 and 21")
    if not 0 <= extra_zero_padding <= 4096:
        raise ValueError("extra zero padding must be between 0 and 4096 bytes")
    allowed_name_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
    if not member_name or member_name in {".", ".."} or any(
        ch not in allowed_name_chars for ch in member_name
    ):
        raise ValueError(
            "member name must be a non-empty plain filename using letters, digits, dot, underscore, or hyphen"
        )
    name_bytes = member_name.encode("ascii") + b"\x00"
    if len(name_bytes) > 256:
        raise ValueError("member name is too long")
    if expected_output_size > CAB_MAX_U32:
        raise ValueError("expected output size exceeds CAB file-size limit")

    parsed = inspect_blocks(data, expected_output_size)
    suffix = data[parsed["framed_bytes_consumed"]:]
    block_payloads = [
        data[block["payload_offset"]:block["payload_end"]]
        for block in parsed["blocks"]
    ]
    block_payloads[-1] += suffix + (b"\x00" * extra_zero_padding)

    cfdata_records = bytearray()
    for block, payload in zip(parsed["blocks"], block_payloads):
        if len(payload) > CAB_MAX_U16:
            raise ValueError(f"CAB CFDATA compressed block {block['index']} exceeds 65535 bytes")
        uncompressed_size = block["uncompressed_size"]
        if uncompressed_size > CAB_MAX_U16:
            raise ValueError(f"CAB CFDATA output block {block['index']} exceeds 65535 bytes")
        # MS-CAB permits a zero checksum to indicate that no checksum is supplied.
        cfdata_records += struct.pack("<IHH", 0, len(payload), uncompressed_size)
        cfdata_records += payload

    if len(parsed["blocks"]) > CAB_MAX_U16:
        raise ValueError("too many blocks for one CAB folder")

    coff_files = CAB_HEADER_SIZE + CAB_FOLDER_SIZE
    cffile = struct.pack(
        "<IIHHHH",
        expected_output_size,
        0,       # uncompressed offset within folder stream
        0,       # folder index
        0,       # DOS date (unspecified)
        0,       # DOS time (unspecified)
        0x0020,  # archive attribute
    ) + name_bytes
    coff_cab_start = coff_files + len(cffile)
    type_compress = (window_bits << 8) | 0x0003  # TCOMP_LZX plus window exponent
    folder = struct.pack("<IHH", coff_cab_start, len(parsed["blocks"]), type_compress)
    cabinet_size = coff_cab_start + len(cfdata_records)
    if cabinet_size > CAB_MAX_U32:
        raise ValueError("synthetic CAB exceeds 32-bit cabinet size limit")
    header = struct.pack(
        "<4sIIIII BB HHHHH",
        b"MSCF",
        0,               # reserved1
        cabinet_size,
        0,               # reserved2
        coff_files,
        0,               # reserved3
        3, 1,            # CAB version 1.3
        1,               # one folder
        1,               # one file
        0,               # flags
        0,               # set ID
        0,               # cabinet index
    )
    if len(header) != CAB_HEADER_SIZE:
        raise AssertionError("internal CAB header size mismatch")
    cab = header + folder + cffile + cfdata_records
    if len(cab) != cabinet_size:
        raise AssertionError("internal CAB size mismatch")

    report = {
        "schema_version": 1,
        "operation": "wrap_candidate_xmem_blocks_as_cab_lzx",
        "warning": "Synthetic CAB adapter only; compatibility and decompression are not verified.",
        "input_size": len(data),
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "expected_output_size": expected_output_size,
        "block_count": len(parsed["blocks"]),
        "window_bits": window_bits,
        "type_compress": f"0x{type_compress:04x}",
        "member_name": member_name,
        "trailing_bytes_appended_to_final_cfdata": len(suffix),
        "extra_zero_padding": extra_zero_padding,
        "cabinet_size": len(cab),
        "cabinet_sha256": hashlib.sha256(cab).hexdigest(),
        "decompressed": False,
        "crc_verified": False,
    }
    return cab, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Extracted TYPE=2 XMem payload")
    parser.add_argument("--expected-size", type=int, required=True, help="BFF entry uncompressed size")
    parser.add_argument("--output", type=Path, required=True, help="Synthetic CAB output path")
    parser.add_argument("--window-bits", type=int, default=17, help="LZX window exponent (default: 17)")
    parser.add_argument("--extra-zero-padding", type=int, default=0, help="Append additional zero bytes to final CFDATA")
    parser.add_argument("--member-name", default="payload.bin", help="Plain ASCII filename inside CAB")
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
        cab, report = build_cab(
            source.read_bytes(), args.expected_size, args.window_bits,
            args.member_name, args.extra_zero_padding,
        )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(cab)
        if report_path is not None:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, XMemBlockError, ValueError) as exc:
        parser.error(str(exc))

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
