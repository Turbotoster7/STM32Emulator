import unittest

from stm32emu import Machine
from tests.firmware import build

ISER, ISPR, IPR, ICSR, VTOR = 0xE000E100, 0xE000E200, 0xE000E400, 0xE000ED04, 0xE000ED08
COUNT_R4 = [0x3401, 0x4770]  # adds r4, #1; bx lr
COUNT_R5 = [0x3501, 0x4770]


class NvicTest(unittest.TestCase):
    def test_interrupt_runs_only_when_enabled(self):
        for enabled in (0, 1):
            with self.subTest(enabled=enabled):
                machine = Machine(build([0xBF00, 0xBF00, 0xBE00], {16: COUNT_R4}))
                machine.bus.write(ISER, enabled)
                machine.bus.write(ISPR, 1)
                self.assertEqual(machine.run(100).r[4], enabled)

    def test_primask_delays_interrupt(self):
        machine = Machine(build([0xB672, 0xBF00, 0xB662, 0xBF00, 0xBE00], {16: COUNT_R4}))
        cpu = machine.cpu
        cpu.step()  # cpsid i
        machine.bus.write(ISER, 1)
        machine.bus.write(ISPR, 1)
        cpu.step()
        self.assertEqual(cpu.active, [])
        cpu.step()  # cpsie i
        cpu.step()
        self.assertEqual(cpu.active, [16])
        self.assertEqual(machine.run(100).r[4], 1)

    def test_priorities(self):
        machine = Machine(build([0xBE00]))
        nvic = machine.cpu.nvic
        machine.bus.write(ISER, 0b11)
        machine.bus.write(IPR, 0x20, 1)
        machine.bus.write(IPR + 1, 0x10, 1)
        machine.bus.write(ISPR, 0b11)
        self.assertEqual(nvic.next_exception(), 17)
        machine.cpu.active.append(17)
        self.assertIsNone(nvic.next_exception())
        self.assertEqual(machine.bus.read(IPR), 0x1020)

    def test_pendsv(self):
        machine = Machine(build([0xBF00, 0xBE00], {14: COUNT_R5}))
        machine.bus.write(ICSR, 1 << 28)
        self.assertEqual(machine.bus.read(ICSR), 1 << 28)
        self.assertEqual(machine.run(100).r[5], 1)

    def test_vector_table_in_sram(self):
        machine = Machine(build([0xDF00, 0xBE00], {12: COUNT_R4}))
        machine.bus.write(0x20000000 + 4 * 11, machine.bus.read(4 * 12))
        machine.bus.write(VTOR, 0x20000000)
        self.assertEqual(machine.run(100).r[4], 1)


if __name__ == "__main__":
    unittest.main()
