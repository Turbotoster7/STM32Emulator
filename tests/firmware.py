import struct

VECTORS = 16 + 43


def build(code, handlers=None):
    """Lay out a full vector table, the main code and the exception handlers."""
    base = 0x08000000 + 4 * VECTORS
    table = [0x20005000, base | 1] + [0] * (VECTORS - 2)
    body = list(code)
    for number, routine in (handlers or {}).items():
        table[number] = base + 2 * len(body) | 1
        body += routine
    return struct.pack(f"<{VECTORS}I{len(body)}H", *table, *body)
