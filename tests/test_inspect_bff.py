import json
import tempfile
import unittest
from pathlib import Path

from scripts.inspect_bff import inspect_file, main


class InspectBFFTests(unittest.TestCase):
    def test_identifies_shift_family_pak_signature_without_claiming_endianness(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "track.bff"
            path.write_bytes(b"PAK " + bytes(128))
            result = inspect_file(path)
        self.assertEqual(result["classification"], "slightly_mad_studios_bff_candidate")
        self.assertEqual(result["size_bytes"], 132)
        self.assertEqual(result["endianness"], "undetermined")
        self.assertFalse(result["archive_index_parsed"])
        self.assertFalse(result["assets_extracted"])

    def test_records_reversed_signature_as_unattributed_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "reversed.bff"
            path.write_bytes(b" KAP" + bytes(12))
            result = inspect_file(path)
        self.assertEqual(result["classification"], "reversed_pak_signature_candidate")
        self.assertEqual(result["endianness"], "undetermined")

    def test_unknown_and_short_files_are_safe(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "unknown.bff"
            path.write_bytes(b"PK")
            result = inspect_file(path)
        self.assertEqual(result["classification"], "unknown")
        self.assertEqual(result["magic_hex"], "504b")

    def test_cli_writes_json_for_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "input"
            root.mkdir()
            (root / "a.bff").write_bytes(b"PAK " + bytes(4))
            (root / "ignore.txt").write_text("not an archive")
            output = Path(temp) / "report.json"
            import sys
            old_argv = sys.argv
            try:
                sys.argv = ["inspect_bff.py", str(root), "--output", str(output)]
                self.assertEqual(main(), 0)
            finally:
                sys.argv = old_argv
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["files_scanned"], 1)
        self.assertEqual(report["results"][0]["classification"], "slightly_mad_studios_bff_candidate")


if __name__ == "__main__":
    unittest.main()
