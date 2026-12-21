import struct
import unittest

from scripts.inspect_pe import PEFormatError, calculate_entropy, find_embedded_dll_candidates, parse_pe


def make_pe32_with_import() -> bytes:
    data = bytearray(0x500)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    struct.pack_into("<I", data, 0x80, 0x00004550)
    # COFF header: x86, one section, timestamp, optional header size, characteristics.
    struct.pack_into("<HHIIIHH", data, 0x84, 0x014C, 1, 1700000000, 0, 0, 224, 0x0102)
    opt = 0x98
    struct.pack_into("<H", data, opt, 0x10B)
    struct.pack_into("<I", data, opt + 16, 0x1000)
    struct.pack_into("<I", data, opt + 28, 0x00400000)
    struct.pack_into("<I", data, opt + 92, 16)
    struct.pack_into("<II", data, opt + 96 + 8, 0x1000, 40)
    sec = opt + 224
    struct.pack_into("<8sIIII", data, sec, b".rdata", 0x200, 0x1000, 0x200, 0x200)
    struct.pack_into("<I", data, sec + 36, 0x60000040)
    # Import descriptor at RVA 0x1000 -> raw 0x200.
    struct.pack_into("<IIIII", data, 0x200, 0x1060, 0, 0, 0x1040, 0x1060)
    data[0x240:0x24D] = b"KERNEL32.dll\0"
    struct.pack_into("<II", data, 0x260, 0x1080, 0)
    struct.pack_into("<H", data, 0x280, 0)
    data[0x282:0x28E] = b"ExitProcess\0"
    return bytes(data)


class ParsePETests(unittest.TestCase):
    def test_calculates_entropy(self):
        self.assertEqual(calculate_entropy(bytes(range(256))), 8.0)
        self.assertEqual(calculate_entropy(b"A" * 64), 0.0)
        self.assertEqual(calculate_entropy(b""), 0.0)

    def test_rejects_section_raw_data_out_of_bounds(self):
        data = bytearray(make_pe32_with_import())
        section = 0x98 + 224
        struct.pack_into("<I", data, section + 16, 0x400)
        with self.assertRaises(PEFormatError):
            parse_pe(bytes(data))

    def test_reads_section_permission_flags(self):
        data = bytearray(make_pe32_with_import())
        section = 0x98 + 224
        struct.pack_into("<I", data, section + 36, 0xE0000020)
        result = parse_pe(bytes(data))
        self.assertEqual(result["sections"][0]["characteristics"], "0xE0000020")
        self.assertTrue(result["sections"][0]["contains_code"])
        self.assertTrue(result["sections"][0]["executable"])
        self.assertTrue(result["sections"][0]["readable"])
        self.assertTrue(result["sections"][0]["writable"])
        self.assertGreater(result["sections"][0]["entropy_bits_per_byte"], 0.0)

    def test_finds_ascii_and_utf16le_dll_name_candidates(self):
        data = b"prefix\0plugin32.dll\0\0" + "codec-helper.dll".encode("utf-16le")
        candidates = find_embedded_dll_candidates(data)
        self.assertEqual({(item["name"], item["encoding"]) for item in candidates},
                         {("plugin32.dll", "ascii"), ("codec-helper.dll", "utf-16le")})

    def test_marks_statically_imported_dll_candidates(self):
        data = make_pe32_with_import() + b"\0plugin32.dll\0"
        result = parse_pe(data)
        candidates = {item["name"].casefold(): item for item in result["embedded_dll_candidates"]}
        self.assertTrue(candidates["kernel32.dll"]["statically_imported"])
        self.assertFalse(candidates["plugin32.dll"]["statically_imported"])

    def test_reads_pe32_architecture_and_imports(self):
        result = parse_pe(make_pe32_with_import())
        self.assertEqual(result["format"], "PE32")
        self.assertEqual(result["architecture"], "x86")
        self.assertEqual(result["entry_point_rva"], 0x1000)
        self.assertEqual(result["imports"][0]["dll"], "KERNEL32.dll")
        self.assertEqual(result["imports"][0]["symbols"][0]["name"], "ExitProcess")

    def test_reads_delay_load_imports(self):
        data = bytearray(make_pe32_with_import())
        optional = 0x98
        # IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT (index 13).
        struct.pack_into("<II", data, optional + 96 + 13 * 8, 0x10A0, 64)
        # RVA-based delay descriptor, followed by a zero terminator.
        struct.pack_into("<IIIIIIII", data, 0x2A0, 1, 0x10E0, 0, 0x1100, 0x1100, 0, 0, 0)
        data[0x2E0:0x2EC] = b"FMODL32.dll\0"
        struct.pack_into("<II", data, 0x300, 0x1120, 0)
        struct.pack_into("<H", data, 0x320, 7)
        data[0x322:0x32E] = b"FMOD_System\0"

        result = parse_pe(bytes(data))
        self.assertEqual(result["delay_imports"][0]["dll"], "FMODL32.dll")
        self.assertEqual(result["delay_imports"][0]["symbols"][0]["name"], "FMOD_System")
        self.assertEqual(result["delay_imports"][0]["symbols"][0]["hint"], 7)

    def test_reads_legacy_va_based_delay_imports(self):
        data = bytearray(make_pe32_with_import())
        optional = 0x98
        struct.pack_into("<II", data, optional + 96 + 13 * 8, 0x10A0, 64)
        # grAttrs=0: name and INT fields are VAs based on image base 0x400000.
        struct.pack_into("<IIIIIIII", data, 0x2A0, 0, 0x4010E0, 0, 0x401100,
                         0x401100, 0, 0, 0)
        data[0x2E0:0x2EC] = b"FMODL32.dll\0"
        struct.pack_into("<II", data, 0x300, 0x1120, 0)
        struct.pack_into("<H", data, 0x320, 3)
        data[0x322:0x32E] = b"FMOD_System\0"

        result = parse_pe(bytes(data))
        self.assertEqual(result["delay_imports"][0]["dll"], "FMODL32.dll")
        self.assertEqual(result["delay_imports"][0]["symbols"][0]["name"], "FMOD_System")

    def test_reads_exports_and_relocation_summary(self):
        data = bytearray(make_pe32_with_import())
        optional = 0x98
        # Export directory (index 0) and base relocation directory (index 5).
        struct.pack_into("<II", data, optional + 96, 0x10A0, 0x80)
        struct.pack_into("<II", data, optional + 96 + 5 * 8, 0x1120, 10)
        # IMAGE_EXPORT_DIRECTORY: one function, one named export.
        struct.pack_into("<IIHHIIIIIII", data, 0x2A0, 0, 0, 0, 0, 0, 1, 1, 1,
                         0x10D0, 0x10D4, 0x10D8)
        struct.pack_into("<I", data, 0x2D0, 0x1150)
        struct.pack_into("<I", data, 0x2D4, 0x10E0)
        struct.pack_into("<H", data, 0x2D8, 0)
        data[0x2E0:0x2E9] = b"GameInit\0"
        # One relocation block with one HIGHLOW (type 3) entry.
        struct.pack_into("<IIH", data, 0x320, 0x1000, 10, 0x3010)

        result = parse_pe(bytes(data))
        self.assertEqual(result["exports"][0]["name"], "GameInit")
        self.assertEqual(result["exports"][0]["ordinal"], 1)
        self.assertEqual(result["exports"][0]["rva"], 0x1150)
        self.assertEqual(result["base_relocations"]["blocks"], 1)
        self.assertEqual(result["base_relocations"]["entries"], 1)
        self.assertEqual(result["base_relocations"]["types"], {"3": 1})

    def test_detects_dynamic_loading_api_hints(self):
        data = bytearray(make_pe32_with_import())
        # Replace the synthetic import symbol with LoadLibraryW.
        data[0x282:0x28E] = b"LoadLibraryW\0"
        result = parse_pe(bytes(data))
        self.assertEqual(len(result["dynamic_loading_hints"]), 1)
        self.assertEqual(result["dynamic_loading_hints"][0]["dll"], "KERNEL32.dll")
        self.assertEqual(result["dynamic_loading_hints"][0]["apis"], ["LoadLibraryW"])

    def test_reads_tls_callbacks(self):
        data = bytearray(make_pe32_with_import())
        optional = 0x98
        # IMAGE_DIRECTORY_ENTRY_TLS (index 9), PE32 IMAGE_TLS_DIRECTORY.
        struct.pack_into("<II", data, optional + 96 + 9 * 8, 0x10A0, 24)
        # TLS callback table is an array of image-base-relative VAs.
        struct.pack_into("<IIIIII", data, 0x2A0, 0, 0, 0, 0x4010C0, 0, 0)
        struct.pack_into("<II", data, 0x2C0, 0x401150, 0)

        result = parse_pe(bytes(data))
        self.assertTrue(result["tls"]["present"])
        self.assertEqual(result["tls"]["callbacks_table_rva"], 0x10C0)
        self.assertEqual(result["tls"]["callbacks"], [0x1150])

    def test_rejects_tls_callback_va_below_image_base(self):
        data = bytearray(make_pe32_with_import())
        optional = 0x98
        struct.pack_into("<II", data, optional + 96 + 9 * 8, 0x10A0, 24)
        struct.pack_into("<IIIIII", data, 0x2A0, 0, 0, 0, 0x1000, 0, 0)
        with self.assertRaises(PEFormatError):
            parse_pe(bytes(data))

    def test_reads_pe32_plus_architecture(self):
        data = bytearray(0x300)
        data[0:2] = b"MZ"
        struct.pack_into("<I", data, 0x3C, 0x80)
        struct.pack_into("<I", data, 0x80, 0x00004550)
        struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 0, 1700000001, 0, 0, 240, 0x0022)
        optional = 0x98
        struct.pack_into("<H", data, optional, 0x20B)
        struct.pack_into("<I", data, optional + 16, 0x1000)
        struct.pack_into("<Q", data, optional + 24, 0x140000000)
        struct.pack_into("<I", data, optional + 108, 16)
        result = parse_pe(bytes(data))
        self.assertEqual(result["format"], "PE32+")
        self.assertEqual(result["architecture"], "x86_64")
        self.assertEqual(result["image_base"], 0x140000000)

    def test_reads_pe32_plus_tls_callbacks(self):
        data = bytearray(0x400)
        data[0:2] = b"MZ"
        struct.pack_into("<I", data, 0x3C, 0x80)
        struct.pack_into("<I", data, 0x80, 0x00004550)
        struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 1, 1700000002, 0, 0, 240, 0x0022)
        optional = 0x98
        image_base = 0x140000000
        struct.pack_into("<H", data, optional, 0x20B)
        struct.pack_into("<Q", data, optional + 24, image_base)
        struct.pack_into("<I", data, optional + 108, 16)
        struct.pack_into("<II", data, optional + 112 + 9 * 8, 0x1000, 40)
        section = optional + 240
        struct.pack_into("<8sIIII", data, section, b".rdata", 0x200, 0x1000, 0x200, 0x200)
        struct.pack_into("<QQQQII", data, 0x200, 0, 0, 0, image_base + 0x1040, 0, 0)
        struct.pack_into("<QQ", data, 0x240, image_base + 0x1150, 0)

        result = parse_pe(bytes(data))
        self.assertTrue(result["tls"]["present"])
        self.assertEqual(result["tls"]["callbacks_table_rva"], 0x1040)
        self.assertEqual(result["tls"]["callbacks"], [0x1150])

    def test_rejects_optional_header_truncated_by_eof(self):
        data = make_pe32_with_import()
        with self.assertRaises(PEFormatError):
            parse_pe(data[:0x98 + 100])

    def test_rejects_non_pe(self):
        with self.assertRaises(PEFormatError):
            parse_pe(b"not a windows executable")

    def test_rejects_truncated_pe(self):
        with self.assertRaises(PEFormatError):
            parse_pe(b"MZ" + bytes(10))


if __name__ == "__main__":
    unittest.main()
