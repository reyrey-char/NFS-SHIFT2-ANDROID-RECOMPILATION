import struct
import tempfile
import unittest
from pathlib import Path

from scripts.extract_bff_entry import extract_entry
from scripts.inspect_bff_v3 import BFFError
from test_inspect_bff_v3 import fixture


class ExtractBFFEntryTests(unittest.TestCase):
    def test_extracts_exact_raw_xmem_payload_and_verifies_stored_crc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive, output = root / "sample.bff", root / "payload.bin"
            archive.write_bytes(fixture())
            result = extract_entry(archive, "cars/test.dds", output)
            self.assertEqual(output.read_bytes(), b"DATA")
            self.assertTrue(result["raw_payload_extracted"])
            self.assertFalse(result["decoded"])
            self.assertFalse(result["decompressed"])
            self.assertTrue(result["stored_crc32_verified"])

    def test_extracts_stored_entry_as_decoded_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive, output = root / "sample.bff", root / "stored.bin"
            archive.write_bytes(fixture(compression=0))
            result = extract_entry(archive, "cars/test.dds", output)
            self.assertEqual(output.read_bytes(), b"DATA")
            self.assertEqual(result["compression"], "stored")
            self.assertTrue(result["decoded"])
            self.assertFalse(result["raw_payload_extracted"])
            self.assertTrue(result["stored_crc32_verified"])

    def test_rejects_unknown_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            archive.write_bytes(fixture())
            with self.assertRaisesRegex(BFFError, "found 0"):
                extract_entry(archive, "missing.bin", Path(tmp) / "out.bin")

    def test_rejects_unsupported_compression(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            archive.write_bytes(fixture(compression=1))
            with self.assertRaisesRegex(BFFError, "only stored and xmem"):
                extract_entry(archive, "cars/test.dds", Path(tmp) / "out.bin")

    def test_rejects_stored_crc_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            data = bytearray(fixture())
            struct.pack_into("<I", data, 0x152, 0x12345678)
            archive.write_bytes(data)
            with self.assertRaisesRegex(BFFError, "stored payload CRC32 mismatch"):
                extract_entry(archive, "cars/test.dds", Path(tmp) / "out.bin")

    def test_rejects_stored_size_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            data = bytearray(fixture(compression=0))
            struct.pack_into("<I", data, 0x144, 99)
            archive.write_bytes(data)
            with self.assertRaisesRegex(BFFError, "stored entry size mismatch"):
                extract_entry(archive, "cars/test.dds", Path(tmp) / "out.bin")

    def test_never_overwrites_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            archive.write_bytes(fixture())
            original = archive.read_bytes()
            with self.assertRaisesRegex(BFFError, "must not overwrite"):
                extract_entry(archive, "cars/test.dds", archive)
            self.assertEqual(archive.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
