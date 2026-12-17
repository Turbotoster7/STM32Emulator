"""USART data path. Bytes move instantly: baud rate and framing are ignored."""

from .bus import BusFault

SR, DR, BRR, CR1, CR2, CR3, GTPR = range(0x00, 0x1C, 4)
TXE, TC = 1 << 7, 1 << 6
UE, TE = 1 << 13, 1 << 3


class USART:
    def __init__(self):
        self.registers = dict.fromkeys((BRR, CR1, CR2, CR3, GTPR), 0)
        self.on_transmit = lambda byte: None

    def _enabled(self, direction):
        return self.registers[CR1] & (UE | direction) == UE | direction

    def _check(self, offset, size):
        if size == 1 or offset % 4 or offset > GTPR:
            raise BusFault(f"bad {size}-byte access to USART offset {offset:#x}")

    def read(self, offset, size):
        self._check(offset, size)
        if offset == SR:
            return TXE | TC
        if offset == DR:
            return 0
        return self.registers[offset]

    def write(self, offset, value, size):
        self._check(offset, size)
        if offset == DR:
            if self._enabled(TE):
                self.on_transmit(value & 0xFF)
        elif offset != SR:
            self.registers[offset] = value
