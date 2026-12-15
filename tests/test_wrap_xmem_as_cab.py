import struct
import unittest

from scripts.wrap_xmem_as_cab import build_cab


class WrapXMemAsCabTests(unittest.TestCase):
    def test_builds_cab_header_folder_file_and_data_records(self):
        payload = b"compressed"
        data = b"\xff\x00\x03" + len(payload).to_bytes(2, "big") + payload + b"\x00" * 5
        cab, report = build_cab(data, 3)

        self.assertEqual(cab[:4], b"MSCF")
        fields = struct.unpack_from("<4sIIIII BB HHHHH", cab, 0)
        self.assertEqual(fields[2], len(cab))
        self.assertEqual(fields[4], 44)
        self.assertEqual(fields[8:10], (1, 1))

        folder = struct.unpack_from("<IHH", cab, 36)
        self.assertEqual(folder[0], 72)
        self.assertEqual(folder[1], 1)
        self.assertEqual(folder[2], 0x1103)

        file_record = struct.unpack_from("<IIHHHH", cab, 44)
        self.assertEqual(file_record[0], 3)
        self.assertEqual(cab[60:72], b"payload.bin\x00")

        csum, cb_data, cb_uncomp = struct.unpack_from("<IHH", cab, 72)
        self.assertEqual(csum, 0)
        self.assertEqual(cb_data, len(payload) + 5)
        self.assertEqual(cb_uncomp, 3)
        self.assertEqual(cab[80:], payload + b"\x00" * 5)
        self.assertEqual(report["trailing_bytes_appended_to_final_cfdata"], 5)
        self.assertFalse(report["decompressed"])

    def test_wraps_multiple_blocks_as_multiple_cfdata_records(self):
        first, second = b"one", b"two"
        data = (
            len(first).to_bytes(2, "big") + first
            + b"\xff\x00\x05" + len(second).to_bytes(2, "big") + second
        )
        cab, report = build_cab(data, 0x8005)
        folder = struct.unpack_from("<IHH", cab, 36)
        self.assertEqual(folder[1], 2)
        offset = folder[0]
        _, first_size, first_out = struct.unpack_from("<IHH", cab, offset)
        self.assertEqual((first_size, first_out), (3, 0x8000))
        self.assertEqual(cab[offset + 8:offset + 11], first)
        offset += 8 + first_size
        _, second_size, second_out = struct.unpack_from("<IHH", cab, offset)
        self.assertEqual((second_size, second_out), (3, 5))
        self.assertEqual(cab[offset + 8:offset + 11], second)
        self.assertEqual(report["block_count"], 2)

    def test_rejects_invalid_window_and_unsafe_name(self):
        payload = b"abc"
        data = b"\xff\x00\x01\x00\x03" + payload
        with self.assertRaisesRegex(ValueError, "window bits"):
            build_cab(data, 1, window_bits=14)
        with self.assertRaisesRegex(ValueError, "plain filename"):
            build_cab(data, 1, member_name="../payload.bin")

    def test_rejects_compressed_block_that_does_not_fit_cab_u16(self):
        payload = b"x" * 65530
        data = b"\xff\x80\x00" + len(payload).to_bytes(2, "big") + payload + b"\x00" * 10
        with self.assertRaisesRegex(ValueError, "exceeds 65535"):
            build_cab(data, 32768)


if __name__ == "__main__":
    unittest.main()
