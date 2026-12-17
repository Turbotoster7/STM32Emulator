"""Reset and clock control. Every clock is ready as soon as it is enabled."""

from .bus import Memory

CR, CFGR, AHBENR, BDCR, CSR = 0x00, 0x04, 0x14, 0x20, 0x24
# register -> (enable bit, ready bit): HSI, HSE and PLL, then LSE, then LSI
READY_BITS = {CR: ((0, 1), (16, 17), (24, 25)), BDCR: ((0, 1),), CSR: ((0, 1),)}


class RCC(Memory):
    def __init__(self):
        super().__init__(0x400)
        self.write(CR, 0x83, 4)
        self.write(AHBENR, 0x14, 4)

    def write(self, offset, value, size):
        super().write(offset, value, size)
        register = offset & ~3
        state = self.read(register, 4)
        for enable, ready in READY_BITS.get(register, ()):
            state = state & ~(1 << ready) | (state >> enable & 1) << ready
        if register == CFGR:  # SWS follows SW
            state = state & ~0xC | (state & 3) << 2
        super().write(register, state, 4)
