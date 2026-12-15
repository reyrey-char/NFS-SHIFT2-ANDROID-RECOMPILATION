import unittest

from scripts.prepare_xmem_lzx_stream import prepare_stream


class PrepareXMemLZXStreamTests(unittest.TestCase):
    def test_extended_block_strips_header_and_preserves_suffix(self):
        payload = b"compressed-payload"
        data = b"\\xff\\x00\\x03" + len(payload).to_bytes(2, "big") + payload + b"\\x00" * 5
        stream, report = prepare_stream(data, 3)

        self.assertEqual(stream, payload + b"\\x00" * 5)
        self.assertEqual(report["trailing_bytes"], 5)
        self.assertEqual(report["trailing_bytes_hex"], "0000000000")
        self.assertTrue(report["trailing_bytes_preserved"])
        self.assertEqual(report["prepared_stream_size"], len(payload) + 5)
        self.assertFalse(report["decompressed"])
        self.assertFalse(report["crc_verified"])

    def test_multiple_blocks_concatenate_payloads_in_order(self):
        first, second = b"first", b"second"
        data = (
            len(first).to_bytes(2, "big") + first
            + b"\\xff\\x00\\x02" + len(second).to_bytes(2, "big") + second
        )
        stream, report = prepare_stream(data, 0x8002)

        self.assertEqual(stream, first + second)
        self.assertEqual(report["block_count"], 2)
        self.assertEqual(report["prepared_stream_size"], len(first) + len(second))

    def test_rejects_invalid_framing(self):
        with self.assertRaises(ValueError):
            prepare_stream(b"\\xff\\x00\\x03\\x00\\x08short", 3)


if __name__ == "__main__":
    unittest.main()
