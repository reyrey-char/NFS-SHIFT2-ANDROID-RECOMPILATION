import json, struct, sys, tempfile, unittest, zlib
from pathlib import Path
from scripts.inspect_bff_v3 import BFFError, inspect_bytes, main

def fixture(name="cars/test.dds", compression=2):
    encoded = name.encode()
    index_size = 0x2A
    names_base = 0x438 + index_size
    names_size = 0x10 + 1 + len(encoded)
    payload = names_base + names_size
    data = bytearray(payload + 4)
    data[:4] = b" KAP"
    struct.pack_into("<I", data, 4, 0x10400003)
    struct.pack_into("<I", data, 8, 1)
    struct.pack_into("<I", data, 0x118, index_size)
    struct.pack_into("<I", data, 0x120, names_size + 0x308)
    data[0x12D] = 0
    struct.pack_into("<Q", data, 0x138, payload)
    struct.pack_into("<I", data, 0x140, 4)
    struct.pack_into("<I", data, 0x144, 4 if compression == 0 else 8)
    data[0x150] = compression
    struct.pack_into("<I", data, 0x152, (~zlib.crc32(b"DATA")) & 0xFFFFFFFF)
    data[0x156:0x15A] = bytes((0x64, 0x64, 0x73, 0))
    struct.pack_into("<Q", data, names_base, names_base + 0x10)
    data[names_base + 0x10] = len(encoded)
    data[names_base + 0x11:names_base + 0x11 + len(encoded)] = encoded
    data[payload:] = b"DATA"
    return bytes(data)

class InspectBFFV3Tests(unittest.TestCase):
    def test_parses_metadata_and_name(self):
        r = inspect_bytes(fixture())
        self.assertEqual((r["version"], r["byte_order"], r["file_count"]), (3, "little", 1))
        self.assertEqual(r["entries"][0]["name"], "cars/test.dds")
        self.assertEqual(r["entries"][0]["compression"], "xmem")
        self.assertEqual(r["entries"][0]["extension"], "dds")
        self.assertFalse(r["assets_extracted"])
        self.assertEqual(r["payload_layout"]["nonempty_payload_count"], 1)
        self.assertEqual(r["payload_layout"]["overlap_count"], 0)
        self.assertTrue(r["payload_layout"]["last_payload_ends_at_eof"])

    def test_rejects_unverified_signature_variant(self):
        b = bytearray(fixture()); b[:4] = b"PAK "
        with self.assertRaisesRegex(BFFError, "unrecognized signature"): inspect_bytes(bytes(b))

    def test_rejects_wrong_index_size(self):
        b = bytearray(fixture()); struct.pack_into("<I", b, 0x118, 0x2B)
        with self.assertRaisesRegex(BFFError, "index size mismatch"): inspect_bytes(bytes(b))

    def test_rejects_payload_overlapping_metadata(self):
        b = bytearray(fixture())
        struct.pack_into("<Q", b, 0x138, 0x130)
        with self.assertRaisesRegex(BFFError, "payload overlaps"): inspect_bytes(bytes(b))

    def test_rejects_data_out_of_bounds(self):
        b = bytearray(fixture()); struct.pack_into("<Q", b, 0x138, len(b)-1); struct.pack_into("<I", b, 0x140, 0x100)
        with self.assertRaisesRegex(BFFError, "data range exceeds"): inspect_bytes(bytes(b))

    def test_reports_payload_alignment_and_eof(self):
        b = bytearray(fixture())
        offset = (len(b) + 15) & ~15
        b.extend(bytes(offset - len(b)) + b"DATA")
        struct.pack_into("<Q", b, 0x138, offset)
        r = inspect_bytes(bytes(b))
        self.assertEqual(r["payload_layout"]["aligned_16_byte_count"], 1)
        self.assertEqual(r["payload_layout"]["maximum_payload_end"], len(b))
        self.assertTrue(r["payload_layout"]["last_payload_ends_at_eof"])

    def test_rejects_name_out_of_bounds(self):
        b = bytearray(fixture()); names_base = 0x438 + 0x2A
        struct.pack_into("<Q", b, names_base, len(b)+100)
        with self.assertRaisesRegex(BFFError, "name offset is outside"): inspect_bytes(bytes(b))

    def test_rejects_unsupported_version_and_flag(self):
        b = bytearray(fixture()); struct.pack_into("<I", b, 4, 0x10400004)
        with self.assertRaisesRegex(BFFError, "unsupported BFF version"): inspect_bytes(bytes(b))
        b = bytearray(fixture()); b[0x12D] = 1
        with self.assertRaisesRegex(BFFError, "unsupported format flag"): inspect_bytes(bytes(b))

    def test_cli_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp)/"one.bff", Path(tmp)/"report.json"
            src.write_bytes(fixture()); old = sys.argv
            try:
                sys.argv = ["inspect_bff_v3.py", str(src), "--output", str(out)]
                self.assertEqual(main(), 0)
            finally: sys.argv = old
            self.assertEqual(json.loads(out.read_text())["valid_files"], 1)

if __name__ == "__main__": unittest.main()
