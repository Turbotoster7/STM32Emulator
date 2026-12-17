import unittest

from stm32emu.loader import parse_hex


def record(address, kind, data):
    body = bytes([len(data)]) + address.to_bytes(2, "big") + bytes([kind]) + data
    return ":" + (body + bytes([-sum(body) & 0xFF])).hex().upper()


BASE = record(0, 4, b"\x08\x00")
END = record(0, 1, b"")


class HexTest(unittest.TestCase):
    def test_known_end_record(self):
        self.assertEqual(END, ":00000001FF")

    def test_gaps_are_filled_with_ff(self):
        text = "\n".join([BASE, record(0, 0, b"ab"), record(4, 0, b"cd"), END])
        self.assertEqual(parse_hex(text), b"ab\xff\xffcd")

    def test_bad_checksum(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            parse_hex(":0000000100")

    def test_address_outside_flash(self):
        with self.assertRaisesRegex(ValueError, "below flash"):
            parse_hex(record(0, 0, b"ab"))


if __name__ == "__main__":
    unittest.main()
