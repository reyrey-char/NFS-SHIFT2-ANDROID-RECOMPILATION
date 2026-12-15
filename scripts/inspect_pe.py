#!/usr/bin/env python3
"""Metadata-only PE32/PE32+ inventory for locally owned Windows game files.

The tool reads executable headers and import tables, computes a SHA-256 digest,
and emits JSON. It never extracts or copies executable sections or game assets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path
from typing import Any

MACHINE_NAMES = {
    0x014C: "x86",
    0x8664: "x86_64",
    0x01C0: "ARM",
    0x01C4: "ARMv7",
    0xAA64: "ARM64",
}
OPTIONAL_MAGIC = {0x10B: "PE32", 0x20B: "PE32+"}
MAX_IMPORTS = 10000
MAX_STRING = 4096


class PEFormatError(ValueError):
    """Raised when a file is not a supported, structurally valid PE image."""


class Reader:
    def __init__(self, data: bytes):
        self.data = data

    def unpack(self, fmt: str, offset: int) -> tuple[Any, ...]:
        size = struct.calcsize(fmt)
        if offset < 0 or offset + size > len(self.data):
            raise PEFormatError(f"truncated structure at file offset 0x{offset:X}")
        return struct.unpack_from(fmt, self.data, offset)

    def cstring(self, offset: int) -> str:
        if offset < 0 or offset >= len(self.data):
            raise PEFormatError(f"string offset outside file: 0x{offset:X}")
        end = self.data.find(b"\0", offset, min(len(self.data), offset + MAX_STRING))
        if end < 0:
            raise PEFormatError(f"unterminated string at file offset 0x{offset:X}")
        return self.data[offset:end].decode("ascii", errors="replace")


def parse_pe(data: bytes) -> dict[str, Any]:
    r = Reader(data)
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise PEFormatError("missing DOS MZ signature")
    pe_offset = r.unpack("<I", 0x3C)[0]
    if r.unpack("<I", pe_offset)[0] != 0x00004550:
        raise PEFormatError("missing PE signature")

    coff = pe_offset + 4
    machine, section_count, timestamp, _sym_ptr, _sym_count, optional_size, characteristics = r.unpack(
        "<HHIIIHH", coff
    )
    optional = coff + 20
    magic = r.unpack("<H", optional)[0]
    if magic not in OPTIONAL_MAGIC:
        raise PEFormatError(f"unsupported optional-header magic 0x{magic:04X}")
    is_pe32_plus = magic == 0x20B
    image_base = r.unpack("<Q" if is_pe32_plus else "<I", optional + (24 if is_pe32_plus else 28))[0]
    entry_rva = r.unpack("<I", optional + 16)[0]
    directory_offset = optional + (112 if is_pe32_plus else 96)
    number_dirs_offset = optional + (108 if is_pe32_plus else 92)
    number_dirs = r.unpack("<I", number_dirs_offset)[0]
    directories = []
    for index in range(min(number_dirs, 16)):
        directories.append(r.unpack("<II", directory_offset + index * 8))

    section_offset = optional + optional_size
    sections = []
    for index in range(section_count):
        off = section_offset + index * 40
        name, virtual_size, virtual_address, raw_size, raw_ptr = r.unpack("<8sIIII", off)
        sections.append({
            "name": name.split(b"\0", 1)[0].decode("ascii", errors="replace"),
            "virtual_address": virtual_address,
            "virtual_size": virtual_size,
            "raw_size": raw_size,
            "raw_offset": raw_ptr,
        })

    def rva_to_offset(rva: int) -> int:
        for section in sections:
            start = section["virtual_address"]
            span = max(section["virtual_size"], section["raw_size"])
            if start <= rva < start + span:
                delta = rva - start
                if delta >= section["raw_size"]:
                    raise PEFormatError(f"RVA 0x{rva:X} points to an unbacked section range")
                result = section["raw_offset"] + delta
                if result >= len(data):
                    raise PEFormatError(f"RVA 0x{rva:X} maps outside file")
                return result
        if rva < len(data):
            return rva
        raise PEFormatError(f"RVA 0x{rva:X} is not mapped by a section")

    imports: list[dict[str, Any]] = []
    if len(directories) > 1:
        import_rva, import_size = directories[1]
        if import_rva and import_size:
            descriptor = rva_to_offset(import_rva)
            width = 8 if is_pe32_plus else 4
            ordinal_mask = 1 << (width * 8 - 1)
            for _ in range(min(import_size // 20 + 1, MAX_IMPORTS)):
                oft, _time, _chain, name_rva, first_thunk = r.unpack("<IIIII", descriptor)
                if not any((oft, name_rva, first_thunk)):
                    break
                dll_name = r.cstring(rva_to_offset(name_rva))
                thunk_rva = oft or first_thunk
                thunk_offset = rva_to_offset(thunk_rva)
                symbols = []
                for item_index in range(MAX_IMPORTS):
                    thunk = r.unpack("<Q" if is_pe32_plus else "<I", thunk_offset + item_index * width)[0]
                    if thunk == 0:
                        break
                    if thunk & ordinal_mask:
                        symbols.append({"ordinal": thunk & 0xFFFF})
                    else:
                        hint_name = rva_to_offset(thunk & (ordinal_mask - 1))
                        hint = r.unpack("<H", hint_name)[0]
                        symbols.append({"name": r.cstring(hint_name + 2), "hint": hint})
                imports.append({"dll": dll_name, "symbols": symbols})
                descriptor += 20
            else:
                raise PEFormatError("import descriptor limit exceeded")

    return {
        "format": OPTIONAL_MAGIC[magic],
        "machine": f"0x{machine:04X}",
        "architecture": MACHINE_NAMES.get(machine, "unknown"),
        "timestamp_unix": timestamp,
        "characteristics": f"0x{characteristics:04X}",
        "image_base": image_base,
        "entry_point_rva": entry_rva,
        "sections": sections,
        "imports": imports,
    }


def inspect_file(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    result: dict[str, Any] = {
        "path": str(path),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    try:
        result["pe"] = parse_pe(data)
        result["status"] = "ok"
    except PEFormatError as exc:
        result["status"] = "not_pe_or_invalid"
        result["error"] = str(exc)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="PC installation directory or one PE file")
    parser.add_argument("--output", type=Path, help="write JSON report here (default: stdout)")
    args = parser.parse_args()
    if not args.path.exists():
        parser.error(f"path does not exist: {args.path}")
    candidates = [args.path] if args.path.is_file() else sorted(
        p for p in args.path.rglob("*") if p.is_file() and p.suffix.lower() in {".exe", ".dll", ".asi", ".ocx"}
    )
    report = {
        "schema_version": 1,
        "scope": "metadata_only_no_asset_extraction",
        "files_scanned": len(candidates),
        "results": [inspect_file(p) for p in candidates],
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
