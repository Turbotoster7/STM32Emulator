"""USART data path. Bytes move instantly: baud rate and framing are ignored."""

from collections import deque

from .bus import BusFault

SR, DR, BRR, CR1, CR2, CR3, GTPR = range(0x00, 0x1C, 4)
TXE, TC, RXNE = 1 << 7, 1 << 6, 1 << 5
UE, TE, RE = 1 << 13, 1 << 3, 1 << 2


class USART:
    def __init__(self):
        self.registers = dict.fromkeys((BRR, CR1, CR2, CR3, GTPR), 0)
        self.on_transmit = lambda byte: None
        self.received = deque()

    def feed(self, data):
        """Queue bytes for the firmware to receive; none are lost to overrun."""
        self.received.extend(data)

    def _readable(self):
        return bool(self.received) and self._enabled(RE)

    def _enabled(self, direction):
        return self.registers[CR1] & (UE | direction) == UE | direction

    def _check(self, offset, size):
        if size == 1 or offset % 4 or offset > GTPR:
            raise BusFault(f"bad {size}-byte access to USART offset {offset:#x}")

    def read(self, offset, size):
        self._check(offset, size)
        if offset == SR:
            return TXE | TC | (RXNE if self._readable() else 0)
        if offset == DR:
            return self.received.popleft() if self._readable() else 0
        return self.registers[offset]

    def write(self, offset, value, size):
        self._check(offset, size)
        if offset == DR:
            if self._enabled(TE):
                self.on_transmit(value & 0xFF)
        elif offset != SR:
            self.registers[offset] = value
