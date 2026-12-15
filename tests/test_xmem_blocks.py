import unittest
from scripts.inspect_xmem_blocks import XMemBlockError, inspect_blocks

class InspectXMemBlocksTests(unittest.TestCase):
    def test_extended_block_header_and_trailing_bytes(self):
        data = b"\xff\x03\x93\x00\xf4" + bytes(244) + b"\x00" * 5
        result = inspect_blocks(data, 915)
        self.assertEqual(result["block_count"], 1)
        self.assertEqual(result["blocks"][0]["uncompressed_size"], 915)
        self.assertEqual(result["blocks"][0]["compressed_size"], 244)
        self.assertEqual(result["framed_bytes_consumed"], 249)
        self.assertEqual(result["trailing_bytes"], 5)
        self.assertFalse(result["decompressed"])

    def test_short_32k_block_header(self):
        data = b"\x00\x04" + bytes(4)
        result = inspect_blocks(data, 0x8000)
        self.assertEqual(result["blocks"][0]["header_kind"], "short_32k")
        self.assertEqual(result["blocks"][0]["compressed_size"], 4)

    def test_multiple_blocks_cover_expected_output(self):
        first = b"\x00\x04" + bytes(4)
        second = b"\xff\x00\x05\x00\x03" + b"abc"
        result = inspect_blocks(first + second, 0x8005)
        self.assertEqual(result["block_count"], 2)
        self.assertEqual(result["declared_output_size"], 0x8005)

    def test_rejects_truncated_extended_header(self):
        with self.assertRaisesRegex(XMemBlockError, "truncated extended"):
            inspect_blocks(b"\xff\x00", 1)

    def test_rejects_payload_overrun(self):
        with self.assertRaisesRegex(XMemBlockError, "exceeds input bounds"):
            inspect_blocks(b"\xff\x00\x01\x00\x08abc", 1)

    def test_rejects_output_overrun(self):
        with self.assertRaisesRegex(XMemBlockError, "exceeds remaining"):
            inspect_blocks(b"\xff\x00\x02\x00\x01x", 1)

    def test_rejects_zero_expected_size(self):
        with self.assertRaisesRegex(XMemBlockError, "must be positive"):
            inspect_blocks(b"", 0)

if __name__ == "__main__":
    unittest.main()
