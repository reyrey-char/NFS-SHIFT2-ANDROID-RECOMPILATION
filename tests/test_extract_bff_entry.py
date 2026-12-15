import tempfile
import unittest
from pathlib import Path
from scripts.extract_bff_entry import extract_entry
from scripts.inspect_bff_v3 import BFFError
from test_inspect_bff_v3 import fixture

class ExtractBFFEntryTests(unittest.TestCase):
    def test_extracts_exact_raw_xmem_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive, output = root / "sample.bff", root / "payload.bin"
            archive.write_bytes(fixture())
            result = extract_entry(archive, "cars/test.dds", output)
            self.assertEqual(output.read_bytes(), b"DATA")
            self.assertTrue(result["raw_payload_extracted"])
            self.assertFalse(result["decompressed"])

    def test_rejects_unknown_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            archive.write_bytes(fixture())
            with self.assertRaisesRegex(BFFError, "found 0"):
                extract_entry(archive, "missing.bin", Path(tmp) / "out.bin")

    def test_rejects_non_xmem_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "sample.bff"
            archive.write_bytes(fixture(compression=0))
            with self.assertRaisesRegex(BFFError, "not xmem"):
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
