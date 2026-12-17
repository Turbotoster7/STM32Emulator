import unittest

from stm32emu import Machine
from stm32emu.systick import CTRL, LOAD, VAL, SysTick
from tests.firmware import build

BASE = 0xE000E000


class SysTickTest(unittest.TestCase):
    def test_period_is_reload_plus_one(self):
        fired = []
        timer = SysTick(lambda: fired.append(step))
        timer.write(LOAD, 9)
        timer.write(CTRL, 7)
        for step in range(1, 31):
            timer.tick()
        self.assertEqual(fired, [10, 20, 30])
        self.assertEqual(timer.read(CTRL), 1 << 16 | 7)
        self.assertEqual(timer.read(CTRL), 7)

    def test_interrupts_wake_an_idle_loop(self):
        machine = Machine(build([0xE7FE], {15: [0x3401, 0x4770]}))  # b .
        machine.bus.write(BASE + LOAD, 99)
        machine.bus.write(BASE + VAL, 0)
        machine.bus.write(BASE + CTRL, 7)
        cpu = machine.run(1000)
        self.assertFalse(cpu.halted)
        self.assertEqual(cpu.r[4], 9)


if __name__ == "__main__":
    unittest.main()
