import struct
import unittest

from stm32emu import BusFault, Machine, UndefinedInstruction


def machine(*code):
    """Build a machine from a vector table followed by raw Thumb opcodes."""
    return Machine(struct.pack(f"<II{len(code)}H", 0x20005000, 0x08000009, *code))


class CpuTest(unittest.TestCase):
    def test_reset_uses_vector_table(self):
        cpu = machine(0xBF00).cpu
        self.assertEqual((cpu.r[13], cpu.r[15]), (0x20005000, 0x08000008))

    def test_loop_sums_one_to_ten(self):
        cpu = machine(
            0x2000,  # movs r0, #0
            0x210A,  # movs r1, #10
            0x1840,  # adds r0, r0, r1
            0x3901,  # subs r1, #1
            0xD1FC,  # bne  -> adds
            0xE7FE,  # b .
        ).run()
        self.assertTrue(cpu.halted)
        self.assertEqual(cpu.r[0], 55)

    def test_call_and_return(self):
        cpu = machine(
            0x2005,          # movs r0, #5
            0xF000, 0xF801,  # bl   double
            0xBE00,          # bkpt
            0xB510,          # double: push {r4, lr}
            0x0044,          # lsls r4, r0, #1
            0x4620,          # mov  r0, r4
            0xBD10,          # pop  {r4, pc}
        ).run()
        self.assertEqual((cpu.r[0], cpu.r[4], cpu.r[13]), (10, 0, 0x20005000))

    def test_subtract_flags(self):
        cpu = machine(0x2001, 0x3802, 0xBE00).run()  # 1 - 2
        self.assertEqual(cpu.r[0], 0xFFFFFFFF)
        self.assertEqual((cpu.n, cpu.z, cpu.c, cpu.v), (True, False, False, False))

    def test_signed_overflow(self):
        # r0 = 0x80000000, then r0 - 1
        cpu = machine(0x2001, 0x07C0, 0x3801, 0xBE00).run()
        self.assertEqual((cpu.r[0], cpu.v), (0x7FFFFFFF, True))

    def test_sram_store_and_signed_load(self):
        cpu = machine(
            0x2120, 0x0609,  # r1 = 0x20000000
            0x20FF, 0x7008,  # strb 0xff -> [r1]
            0x2200, 0x568B,  # ldrsb r3, [r1, r2]
            0xBE00,
        ).run()
        self.assertEqual(cpu.r[3], 0xFFFFFFFF)

    def test_flash_is_read_only(self):
        with self.assertRaises(BusFault):
            machine(0x2100, 0x6008).run()  # str r0, [r1] with r1 = 0

    def test_undefined_instruction(self):
        with self.assertRaises(UndefinedInstruction):
            machine(0xDE00).run()


if __name__ == "__main__":
    unittest.main()
