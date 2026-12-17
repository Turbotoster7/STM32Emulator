import unittest

from stm32emu import Machine
from stm32emu.rcc import CFGR, CR, RCC


class RccTest(unittest.TestCase):
    def test_reset_value(self):
        self.assertEqual(RCC().read(CR, 4), 0x83)

    def test_ready_follows_enable(self):
        rcc = RCC()
        rcc.write(CR, 1 << 24 | 1 << 16 | 1, 4)
        self.assertEqual(rcc.read(CR, 4), 0x03030003)
        rcc.write(CR, 1, 4)
        self.assertEqual(rcc.read(CR, 4), 0x3)

    def test_system_clock_switch(self):
        rcc = RCC()
        rcc.write(CFGR, 0b10, 4)
        self.assertEqual(rcc.read(CFGR, 4), 0b1010)

    def test_flash_wait_states_can_be_set(self):
        bus = Machine(bytes(8)).bus
        bus.write(0x40022000, 0x32)
        self.assertEqual(bus.read(0x40022000), 0x32)


if __name__ == "__main__":
    unittest.main()
