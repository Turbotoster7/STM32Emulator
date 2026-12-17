"""Load firmware images: raw .bin, or Intel HEX when the suffix is .hex."""

from pathlib import Path

FLASH_BASE = 0x08000000


def load(path):
    path = Path(path)
    if path.suffix.lower() in (".hex", ".ihex"):
        return parse_hex(path.read_text())
    return path.read_bytes()


def parse_hex(text):
    image = bytearray()
    upper = 0
    for number, line in enumerate(text.split(), 1):
        if not line.startswith(":"):
            raise ValueError(f"record {number}: missing ':'")
        record = bytes.fromhex(line[1:])
        if len(record) < 5 or len(record) != record[0] + 5:
            raise ValueError(f"record {number}: wrong length")
        if sum(record) & 0xFF:
            raise ValueError(f"record {number}: bad checksum")
        kind, data = record[3], record[4:-1]
        if kind == 0:
            offset = upper + int.from_bytes(record[1:3], "big") - FLASH_BASE
            if offset < 0:
                raise ValueError(f"record {number}: address below flash")
            if len(image) < offset + len(data):  # erased flash reads as 0xff
                image.extend(b"\xff" * (offset + len(data) - len(image)))
            image[offset:offset + len(data)] = data
        elif kind == 1:
            break
        elif kind == 2:
            upper = int.from_bytes(data, "big") << 4
        elif kind == 4:
            upper = int.from_bytes(data, "big") << 16
    return bytes(image)
