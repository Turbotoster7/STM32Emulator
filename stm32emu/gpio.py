"""STM32F1 GPIO port: CRL, CRH, IDR, ODR, BSRR, BRR and LCKR (storage only)."""

from .bus import BusFault

CRL, CRH, IDR, ODR, BSRR, BRR, LCKR = range(0x00, 0x1C, 4)


class GPIO:
    def __init__(self, name):
        self.name = name
        self.config = 0x4444444444444444  # CRH:CRL, every pin a floating input
        self.output = 0
        self.inputs = 0  # levels driven from outside, one bit per pin
        self.lock = 0
        self.listeners = []  # called as listener(port, pin, level)

    def is_output(self, pin):
        return bool(self.config >> 4 * pin & 3)

    def read(self, offset, size):
        self._check(offset, size)
        if offset == CRL:
            return self.config & 0xFFFFFFFF
        if offset == CRH:
            return self.config >> 32
        if offset == IDR:
            outputs = sum(1 << pin for pin in range(16) if self.is_output(pin))
            return self.output & outputs | self.inputs & ~outputs & 0xFFFF
        if offset == ODR:
            return self.output
        return self.lock if offset == LCKR else 0  # BSRR and BRR are write-only

    def write(self, offset, value, size):
        self._check(offset, size)
        if offset == CRL:
            self.config = self.config >> 32 << 32 | value
        elif offset == CRH:
            self.config = self.config & 0xFFFFFFFF | value << 32
        elif offset == ODR:
            self._set_output(value & 0xFFFF)
        elif offset == BSRR:  # when a pin is both set and reset, set wins
            self._set_output(self.output & ~(value >> 16) | value & 0xFFFF)
        elif offset == BRR:
            self._set_output(self.output & ~(value & 0xFFFF))
        elif offset == LCKR:
            self.lock = value

    def _check(self, offset, size):
        if size != 4 or offset % 4 or offset > LCKR:
            raise BusFault(f"bad {size}-byte access to GPIO{self.name} offset {offset:#x}")

    def _set_output(self, value):
        changed = self.output ^ value
        self.output = value
        for pin in range(16):
            if changed >> pin & 1 and self.is_output(pin):
                for listener in self.listeners:
                    listener(self.name, pin, value >> pin & 1)
