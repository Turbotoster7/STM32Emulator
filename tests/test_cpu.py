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

    def test_store_and_load_multiple(self):
        cpu = machine(
            0x2020, 0x0600,  # r0 = 0x20000000
            0x2107, 0x2209,  # r1 = 7, r2 = 9
            0xC006,          # stmia r0!, {r1, r2}
            0x3808,          # subs r0, #8
            0xC818,          # ldmia r0!, {r3, r4}
            0xBE00,
        ).run()
        self.assertEqual((cpu.r[0], cpu.r[3], cpu.r[4]), (0x20000008, 7, 9))

    def test_load_multiple_into_base(self):
        # ldmia r0, {r0, r1} with r0 = 0 reads the vector table
        cpu = machine(0x2000, 0xC803, 0xBE00).run()
        self.assertEqual((cpu.r[0], cpu.r[1]), (0x20005000, 0x08000009))

    def test_extend(self):
        # r0 = ~0x7f = 0xffffff80
        cpu = machine(0x207F, 0x43C0, 0xB2C1, 0xB242, 0xB283, 0xB204, 0xBE00).run()
        self.assertEqual(cpu.r[1:5], [0x80, 0xFFFFFF80, 0xFF80, 0xFFFFFF80])

    def test_byte_reversal(self):
        # r0 = 0x08000009, read from the reset vector
        cpu = machine(0x2104, 0x6808, 0xBA02, 0xBA43, 0xBAC4, 0xBE00).run()
        self.assertEqual(cpu.r[2:5], [0x09000008, 0x00080900, 0x00000900])

    def test_compare_and_branch(self):
        cpu = machine(
            0x2000,  # movs r0, #0
            0xB900,  # cbnz r0, +0 (not taken)
            0xB108,  # cbz  r0, skips the next two
            0x2101, 0x2102,
            0x2203, 0xBE00,
        ).run()
        self.assertEqual((cpu.r[1], cpu.r[2]), (0, 3))

    def test_flash_is_read_only(self):
        with self.assertRaises(BusFault):
            machine(0x2100, 0x6008).run()  # str r0, [r1] with r1 = 0

    def test_undefined_instruction(self):
        with self.assertRaises(UndefinedInstruction):
            machine(0xDE00).run()

    def test_special_registers(self):
        cpu = machine(
            0x2000,          # movs r0, #0          ; Z = 1
            0xF3EF, 0x8100,  # mrs  r1, apsr
            0x2201,          # movs r2, #1
            0xF382, 0x8810,  # msr  primask, r2
            0xF3EF, 0x8310,  # mrs  r3, primask
            0xF3EF, 0x8408,  # mrs  r4, msp
            0xF381, 0x8800,  # msr  apsr_nzcvq, r1
            0xF3BF, 0x8F5F,  # dmb
            0xBE00,
        ).run()
        self.assertEqual(cpu.r[1:5], [1 << 30, 1, 1, 0x20005000])
        self.assertTrue(cpu.z)

    def test_unknown_special_register(self):
        with self.assertRaises(UndefinedInstruction):
            machine(0xF3EF, 0x80FF).run()

    def test_if_then_else(self):
        for value, expected in ((5, 1), (6, 2)):
            with self.subTest(value=value):
                cpu = machine(
                    0x2000 | value,
                    0x2805,  # cmp   r0, #5
                    0xBF0C,  # ite   eq
                    0x2101,  # moveq r1, #1
                    0x2102,  # movne r1, #2
                    0x2203,  # movs  r2, #3
                    0xBE00,
                ).run()
                self.assertEqual((cpu.r[1], cpu.r[2]), (expected, 3))

    def test_it_block_keeps_flags(self):
        cpu = machine(0x2000, 0xBF04, 0x2101, 0x2202, 0xBE00).run()  # itt eq
        self.assertEqual((cpu.r[1], cpu.r[2], cpu.z), (1, 2, True))

    def test_it_block_skips_long_instruction(self):
        cpu = machine(0x2001, 0xBF08, 0xF000, 0xF801, 0x2107, 0xBE00).run()  # bleq
        self.assertEqual((cpu.r[1], cpu.r[14]), (7, 0))


if __name__ == "__main__":
    unittest.main()
