#!/usr/bin/env python3
"""Metadata-only PE32/PE32+ inventory for locally owned Windows game files.

The tool reads executable headers and import tables, computes a SHA-256 digest,
and emits JSON. It never extracts or copies executable sections or game assets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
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




def calculate_entropy(data: bytes) -> float:
    """Return Shannon entropy in bits per byte (0 for an empty buffer)."""
    if not data:
        return 0.0
    counts = [0] * 256
    for value in data:
        counts[value] += 1
    length = len(data)
    return -sum(
        (count / length) * math.log2(count / length)
        for count in counts
        if count
    )


def find_embedded_dll_candidates(data: bytes) -> list[dict[str, Any]]:
    """Find embedded DLL-name strings; candidates are not proof of runtime loading."""
    patterns = (
        ("ascii", re.compile(rb"(?i)(?<![A-Za-z0-9_.-])[A-Za-z0-9_.-]{1,120}\.dll(?![A-Za-z0-9_.-])")),
        ("utf-16le", re.compile(rb"(?i)(?:[A-Za-z0-9_.-]\x00){1,120}\.\x00d\x00l\x00l\x00")),
    )
    candidates: dict[tuple[str, str], dict[str, Any]] = {}
    for encoding, pattern in patterns:
        codec = "ascii" if encoding == "ascii" else "utf-16le"
        for match in pattern.finditer(data):
            if encoding == "utf-16le" and match.start() > 0 and data[match.start() - 1] != 0:
                continue
            try:
                name = match.group().decode(codec)
            except UnicodeDecodeError:
                continue
            key = (name.casefold(), encoding)
            candidates.setdefault(key, {"name": name, "offset": match.start(), "encoding": encoding})
    return sorted(candidates.values(), key=lambda item: (item["offset"], item["name"].casefold(), item["encoding"]))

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
    if optional_size < 2 or optional + optional_size > len(data):
        raise PEFormatError("optional header extends beyond file or is too small")
    magic = r.unpack("<H", optional)[0]
    if magic not in OPTIONAL_MAGIC:
        raise PEFormatError(f"unsupported optional-header magic 0x{magic:04X}")
    is_pe32_plus = magic == 0x20B
    image_base = r.unpack("<Q" if is_pe32_plus else "<I", optional + (24 if is_pe32_plus else 28))[0]
    entry_rva = r.unpack("<I", optional + 16)[0]
    directory_offset = optional + (112 if is_pe32_plus else 96)
    number_dirs_offset = optional + (108 if is_pe32_plus else 92)
    minimum_optional = 112 if is_pe32_plus else 96
    if optional_size < minimum_optional:
        raise PEFormatError("optional header is too small for data directories")
    number_dirs = min(r.unpack("<I", number_dirs_offset)[0], (optional_size - minimum_optional) // 8)
    directories = []
    for index in range(min(number_dirs, 16)):
        directories.append(r.unpack("<II", directory_offset + index * 8))

    section_offset = optional + optional_size
    sections = []
    for index in range(section_count):
        off = section_offset + index * 40
        name, virtual_size, virtual_address, raw_size, raw_ptr = r.unpack("<8sIIII", off)
        if raw_size and raw_ptr + raw_size > len(data):
            raise PEFormatError(f"section {index} raw data extends beyond file")
        section_flags = r.unpack("<I", off + 36)[0]
        raw_section = data[raw_ptr:raw_ptr + raw_size] if raw_size else b""
        sections.append({
            "name": name.split(b"\0", 1)[0].decode("ascii", errors="replace"),
            "virtual_address": virtual_address,
            "virtual_size": virtual_size,
            "raw_size": raw_size,
            "raw_offset": raw_ptr,
            "entropy_bits_per_byte": round(calculate_entropy(raw_section), 4) if raw_size else None,
            "characteristics": f"0x{section_flags:08X}",
            "contains_code": bool(section_flags & 0x00000020),
            "contains_initialized_data": bool(section_flags & 0x00000040),
            "contains_uninitialized_data": bool(section_flags & 0x00000080),
            "executable": bool(section_flags & 0x20000000),
            "readable": bool(section_flags & 0x40000000),
            "writable": bool(section_flags & 0x80000000),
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

    width = 8 if is_pe32_plus else 4
    ordinal_mask = 1 << (width * 8 - 1)

    def read_thunks(thunk_rva: int) -> list[dict[str, Any]]:
        thunk_offset = rva_to_offset(thunk_rva)
        symbols = []
        for item_index in range(MAX_IMPORTS):
            thunk = r.unpack("<Q" if is_pe32_plus else "<I", thunk_offset + item_index * width)[0]
            if thunk == 0:
                return symbols
            if thunk & ordinal_mask:
                symbols.append({"ordinal": thunk & 0xFFFF})
            else:
                hint_name = rva_to_offset(thunk & (ordinal_mask - 1))
                hint = r.unpack("<H", hint_name)[0]
                symbols.append({"name": r.cstring(hint_name + 2), "hint": hint})
        raise PEFormatError("import thunk limit exceeded")

    imports: list[dict[str, Any]] = []
    if len(directories) > 1:
        import_rva, import_size = directories[1]
        if import_rva and import_size:
            descriptor = rva_to_offset(import_rva)
            for _ in range(min(import_size // 20 + 1, MAX_IMPORTS)):
                oft, _time, _chain, name_rva, first_thunk = r.unpack("<IIIII", descriptor)
                if not any((oft, _time, _chain, name_rva, first_thunk)):
                    break
                dll_name = r.cstring(rva_to_offset(name_rva))
                imports.append({"dll": dll_name, "symbols": read_thunks(oft or first_thunk)})
                descriptor += 20
            else:
                raise PEFormatError("import descriptor limit exceeded")

    delay_imports: list[dict[str, Any]] = []
    if len(directories) > 13:
        delay_rva, delay_size = directories[13]
        if delay_rva and delay_size:
            descriptor = rva_to_offset(delay_rva)
            for _ in range(min(delay_size // 32 + 1, MAX_IMPORTS)):
                (attributes, name_value, _module_handle, iat_value, int_value,
                 _bound_iat, _unload_iat, timestamp_value) = r.unpack("<IIIIIIII", descriptor)
                if not any((attributes, name_value, _module_handle, iat_value, int_value, _bound_iat, _unload_iat, timestamp_value)):
                    break
                # grAttrs bit 0 means descriptor fields are RVAs; otherwise they are VAs.
                def delay_value_to_rva(value: int) -> int:
                    if value == 0:
                        return 0
                    if attributes & 1:
                        return value
                    if value < image_base:
                        raise PEFormatError("delay-import VA is below image base")
                    return value - image_base

                name_rva = delay_value_to_rva(name_value)
                thunk_rva = delay_value_to_rva(int_value or iat_value)
                if not name_rva or not thunk_rva:
                    raise PEFormatError("delay-import descriptor is missing name or thunk table")
                delay_imports.append({
                    "dll": r.cstring(rva_to_offset(name_rva)),
                    "symbols": read_thunks(thunk_rva),
                    "attributes": f"0x{attributes:08X}",
                })
                descriptor += 32
            else:
                raise PEFormatError("delay-import descriptor limit exceeded")


    exports: list[dict[str, Any]] = []
    if len(directories) > 0:
        export_rva, export_size = directories[0]
        if export_rva and export_size:
            export_offset = rva_to_offset(export_rva)
            (_characteristics, _export_time, _major, _minor, _dll_name,
             ordinal_base, function_count, name_count, functions_rva,
             names_rva, ordinals_rva) = r.unpack("<IIHHIIIIIII", export_offset)
            if function_count > MAX_IMPORTS or name_count > MAX_IMPORTS:
                raise PEFormatError("export table limit exceeded")
            function_table = rva_to_offset(functions_rva) if function_count else 0
            name_table = rva_to_offset(names_rva) if name_count else 0
            ordinal_table = rva_to_offset(ordinals_rva) if name_count else 0
            names_by_index: dict[int, str] = {}
            for index in range(name_count):
                name_rva = r.unpack("<I", name_table + index * 4)[0]
                ordinal_index = r.unpack("<H", ordinal_table + index * 2)[0]
                if ordinal_index >= function_count:
                    raise PEFormatError("export name ordinal index is out of range")
                names_by_index[ordinal_index] = r.cstring(rva_to_offset(name_rva))
            for index in range(function_count):
                function_rva = r.unpack("<I", function_table + index * 4)[0]
                if function_rva == 0:
                    continue
                item: dict[str, Any] = {"ordinal": ordinal_base + index, "rva": function_rva}
                if index in names_by_index:
                    item["name"] = names_by_index[index]
                if export_rva <= function_rva < export_rva + export_size:
                    item["forwarder"] = r.cstring(rva_to_offset(function_rva))
                exports.append(item)

    tls_summary: dict[str, Any] = {
        "present": False,
        "callbacks": [],
    }
    if len(directories) > 9:
        tls_rva, tls_size = directories[9]
        if tls_rva and tls_size:
            tls_offset = rva_to_offset(tls_rva)
            pointer_format = "<Q" if is_pe32_plus else "<I"
            pointer_size = 8 if is_pe32_plus else 4
            expected_size = 40 if is_pe32_plus else 24
            if tls_size < expected_size:
                raise PEFormatError("TLS directory is smaller than its structure")
            if is_pe32_plus:
                (tls_start, tls_end, tls_index, callbacks_va,
                 zero_fill, tls_characteristics) = r.unpack("<QQQQII", tls_offset)
            else:
                (tls_start, tls_end, tls_index, callbacks_va,
                 zero_fill, tls_characteristics) = r.unpack("<IIIIII", tls_offset)

            def tls_va_to_rva(value: int) -> int:
                if value == 0:
                    return 0
                if value < image_base:
                    raise PEFormatError("TLS callback VA is below image base")
                return value - image_base

            callbacks: list[int] = []
            callbacks_rva = tls_va_to_rva(callbacks_va)
            if callbacks_rva:
                callbacks_offset = rva_to_offset(callbacks_rva)
                for index in range(MAX_IMPORTS):
                    callback_va = r.unpack(pointer_format, callbacks_offset + index * pointer_size)[0]
                    if callback_va == 0:
                        break
                    callbacks.append(tls_va_to_rva(callback_va))
                else:
                    raise PEFormatError("TLS callback limit exceeded")

            tls_summary = {
                "present": True,
                "raw_data_start_rva": tls_va_to_rva(tls_start),
                "raw_data_end_rva": tls_va_to_rva(tls_end),
                "index_rva": tls_va_to_rva(tls_index),
                "callbacks_table_rva": callbacks_rva,
                "callbacks": callbacks,
                "zero_fill_size": zero_fill,
                "characteristics": f"0x{tls_characteristics:08X}",
            }

    relocation_summary: dict[str, Any] = {"blocks": 0, "entries": 0, "types": {}}
    if len(directories) > 5:
        reloc_rva, reloc_size = directories[5]
        if reloc_rva and reloc_size:
            cursor = rva_to_offset(reloc_rva)
            end = cursor + reloc_size
            if end > len(data):
                raise PEFormatError("relocation directory extends beyond file")
            while cursor < end:
                page_rva, block_size = r.unpack("<II", cursor)
                if page_rva == 0 and block_size == 0:
                    break
                if block_size < 8 or block_size % 2 or cursor + block_size > end:
                    raise PEFormatError("invalid base-relocation block size")
                entry_count = (block_size - 8) // 2
                for index in range(entry_count):
                    encoded = r.unpack("<H", cursor + 8 + index * 2)[0]
                    kind = encoded >> 12
                    key = str(kind)
                    relocation_summary["types"][key] = relocation_summary["types"].get(key, 0) + 1
                    relocation_summary["entries"] += 1
                relocation_summary["blocks"] += 1
                cursor += block_size

    dynamic_loading_api_names = {
        "LoadLibraryA", "LoadLibraryW", "LoadLibraryExA", "LoadLibraryExW",
        "GetProcAddress", "LdrLoadDll",
    }
    dynamic_loading_hints = []
    for import_kind, entries in (("normal", imports), ("delay", delay_imports)):
        for entry in entries:
            matched = sorted(
                symbol["name"] for symbol in entry["symbols"]
                if "name" in symbol and symbol["name"] in dynamic_loading_api_names
            )
            if matched:
                dynamic_loading_hints.append({
                    "import_kind": import_kind,
                    "dll": entry["dll"],
                    "apis": matched,
                    "meaning": "may_resolve_or_load_modules_at_runtime",
                })

    imported_dll_names = {entry["dll"].casefold() for entry in imports + delay_imports}
    embedded_dll_candidates = find_embedded_dll_candidates(data)
    for candidate in embedded_dll_candidates:
        candidate["statically_imported"] = candidate["name"].casefold() in imported_dll_names

    return {
        "format": OPTIONAL_MAGIC[magic],
        "machine": f"0x{machine:04X}",
        "architecture": MACHINE_NAMES.get(machine, "unknown"),
        "timestamp_unix": timestamp,
        "characteristics": f"0x{characteristics:04X}",
        "image_base": image_base,
        "entry_point_rva": entry_rva,
        "sections": sections,
        "embedded_dll_candidates": embedded_dll_candidates,
        "imports": imports,
        "delay_imports": delay_imports,
        "exports": exports,
        "tls": tls_summary,
        "dynamic_loading_hints": dynamic_loading_hints,
        "base_relocations": relocation_summary,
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
