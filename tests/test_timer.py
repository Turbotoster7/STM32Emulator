import unittest

from stm32emu import Machine
from stm32emu.timer import ARR, CNT, CR1, DIER, EGR, PSC, SR, Timer
from tests.firmware import build

TIM2 = 0x40000000


class TimerTest(unittest.TestCase):
    def test_prescaler_and_reload(self):
        timer = Timer(lambda: None)
        timer.write(PSC, 1, 4)
        timer.write(ARR, 4, 4)
        timer.write(CR1, 1, 4)
        for _ in range(9):
            timer.tick()
        self.assertEqual((timer.read(CNT, 4), timer.read(SR, 4)), (4, 0))
        timer.tick()
        self.assertEqual((timer.read(CNT, 4), timer.read(SR, 4)), (0, 1))

    def test_one_pulse_stops(self):
        timer = Timer(lambda: None)
        timer.write(ARR, 1, 4)
        timer.write(CR1, 1 | 1 << 3, 4)
        for _ in range(5):
            timer.tick()
        self.assertEqual((timer.read(CR1, 4), timer.read(CNT, 4)), (1 << 3, 0))

    def test_software_update_and_flag_clear(self):
        timer = Timer(lambda: None)
        timer.write(EGR, 1, 4)
        self.assertEqual(timer.read(SR, 4), 1)
        timer.write(SR, 0, 4)
        self.assertEqual(timer.read(SR, 4), 0)

    def test_update_interrupt(self):
        handler = [
            0x2000,  # movs r0, #0
            0x6128,  # str  r0, [r5, #16]   ; TIM2_SR
            0x3401,  # adds r4, #1
            0x4770,  # bx   lr
        ]
        main = [0x2540, 0x062D, 0xE7FE]  # r5 = TIM2; b .
        machine = Machine(build(main, {16 + 28: handler}))
        machine.bus.write(TIM2 + ARR, 99)
        machine.bus.write(TIM2 + DIER, 1)
        machine.bus.write(TIM2 + CR1, 1)
        machine.bus.write(0xE000E100, 1 << 28)
        self.assertEqual(machine.run(1000).r[4], 9)


if __name__ == "__main__":
    unittest.main()
