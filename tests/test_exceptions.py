import unittest

from stm32emu import BusFault, Machine
from tests.firmware import build


class ExceptionTest(unittest.TestCase):
    def test_supervisor_call(self):
        svc = [
            0xF3EF, 0x8405,  # mrs  r4, ipsr
            0x2009,          # movs r0, #9       ; undone by the return
            0x4770,          # bx   lr
        ]
        cpu = Machine(build([0x2005, 0xDF00, 0x2501, 0xBE00], {11: svc})).run(100)
        self.assertEqual((cpu.r[0], cpu.r[4], cpu.r[5]), (5, 11, 1))
        self.assertEqual((cpu.r[13], cpu.active), (0x20005000, []))

    def test_return_with_pop_and_unaligned_stack(self):
        svc = [0xB510, 0xBD10]  # push {r4, lr}; pop {r4, pc}
        cpu = Machine(build([0xB081, 0xDF00, 0xBE00], {11: svc})).run(100)  # sub sp, #4
        self.assertTrue(cpu.halted)
        self.assertEqual(cpu.r[13], 0x20004FFC)

    def test_missing_handler(self):
        with self.assertRaisesRegex(BusFault, "exception 11"):
            Machine(build([0xDF00])).run(100)


if __name__ == "__main__":
    unittest.main()
