import struct
import unittest

from scripts.inspect_pe import PEFormatError, parse_pe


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
    # Import descriptor at RVA 0x1000 -> raw 0x200.
    struct.pack_into("<IIIII", data, 0x200, 0x1060, 0, 0, 0x1040, 0x1060)
    data[0x240:0x24D] = b"KERNEL32.dll\0"
    struct.pack_into("<II", data, 0x260, 0x1080, 0)
    struct.pack_into("<H", data, 0x280, 0)
    data[0x282:0x28E] = b"ExitProcess\0"
    return bytes(data)


class ParsePETests(unittest.TestCase):
    def test_reads_pe32_architecture_and_imports(self):
        result = parse_pe(make_pe32_with_import())
        self.assertEqual(result["format"], "PE32")
        self.assertEqual(result["architecture"], "x86")
        self.assertEqual(result["entry_point_rva"], 0x1000)
        self.assertEqual(result["imports"][0]["dll"], "KERNEL32.dll")
        self.assertEqual(result["imports"][0]["symbols"][0]["name"], "ExitProcess")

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

    def test_rejects_non_pe(self):
        with self.assertRaises(PEFormatError):
            parse_pe(b"not a windows executable")

    def test_rejects_truncated_pe(self):
        with self.assertRaises(PEFormatError):
            parse_pe(b"MZ" + bytes(10))


if __name__ == "__main__":
    unittest.main()
