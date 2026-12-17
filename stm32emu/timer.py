"""Time base of TIM2 to TIM4: up-counting, with prescaler and update interrupt.

Channels are not implemented, and PSC and ARR take effect immediately.
"""

from .bus import BusFault

CR1, DIER, SR, EGR, CNT, PSC, ARR = 0x00, 0x0C, 0x10, 0x14, 0x24, 0x28, 0x2C
ENABLE, ONE_PULSE, UPDATE = 1 << 0, 1 << 3, 1 << 0


class Timer:
    def __init__(self, interrupt):
        self.interrupt = interrupt  # called for as long as the line is high
        self.registers = dict.fromkeys(range(0x00, 0x50, 4), 0)
        self.registers[ARR] = 0xFFFF
        self.prescaler = 0

    def tick(self):
        registers = self.registers
        if registers[CR1] & ENABLE and registers[ARR]:
            self.prescaler += 1
            if self.prescaler > registers[PSC]:
                self.prescaler = 0
                registers[CNT] += 1
                if registers[CNT] > registers[ARR]:
                    self._update()
                    if registers[CR1] & ONE_PULSE:
                        registers[CR1] &= ~ENABLE
        if registers[SR] & registers[DIER] & UPDATE:
            self.interrupt()

    def _update(self):
        self.prescaler = self.registers[CNT] = 0
        self.registers[SR] |= UPDATE

    def read(self, offset, size):
        self._check(offset, size)
        return self.registers[offset]

    def write(self, offset, value, size):
        self._check(offset, size)
        if offset == SR:  # flags are cleared by writing zero
            self.registers[SR] &= value
        elif offset == EGR:
            if value & UPDATE:
                self._update()
        else:
            self.registers[offset] = value & 0xFFFF

    def _check(self, offset, size):
        if size == 1 or offset not in self.registers:
            raise BusFault(f"bad {size}-byte access to timer offset {offset:#x}")
