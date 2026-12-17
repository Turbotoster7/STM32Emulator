"""Address bus and plain memory. All accesses are little-endian."""


class BusFault(Exception):
    pass


class Memory:
    def __init__(self, size, writable=True):
        self.data = bytearray(size)
        self.writable = writable

    def read(self, offset, size):
        return int.from_bytes(self.data[offset:offset + size], "little")

    def write(self, offset, value, size):
        if not self.writable:
            raise BusFault(f"write to read-only memory at offset {offset:#x}")
        value &= (1 << (8 * size)) - 1
        self.data[offset:offset + size] = value.to_bytes(size, "little")


class Bus:
    def __init__(self):
        self.regions = []

    def attach(self, base, size, device):
        self.regions.append((base, size, device))

    def _find(self, address, size):
        for base, length, device in self.regions:
            if base <= address and address + size <= base + length:
                return device, address - base
        raise BusFault(f"no device at {address:#010x}")

    def read(self, address, size=4):
        device, offset = self._find(address, size)
        return device.read(offset, size)

    def write(self, address, value, size=4):
        device, offset = self._find(address, size)
        device.write(offset, value, size)
