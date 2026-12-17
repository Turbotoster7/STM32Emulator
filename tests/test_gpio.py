import unittest

from examples.blink import FIRMWARE
from stm32emu import BusFault, Machine
from stm32emu.gpio import BRR, BSRR, CRL, GPIO, IDR, ODR


class GpioTest(unittest.TestCase):
    def setUp(self):
        self.port = GPIO("A")
        self.events = []
        self.port.listeners.append(lambda *event: self.events.append(event))

    def test_bsrr_and_brr(self):
        self.port.write(CRL, 0x44444422, 4)  # PA0 and PA1 are outputs
        self.port.write(BSRR, 0b11, 4)
        self.port.write(BRR, 0b01, 4)
        self.assertEqual(self.port.read(ODR, 4), 0b10)
        self.assertEqual(self.events, [("A", 0, 1), ("A", 1, 1), ("A", 0, 0)])

    def test_set_wins_over_reset(self):
        self.port.write(BSRR, 1 << 16 | 1, 4)
        self.assertEqual(self.port.read(ODR, 4), 1)

    def test_idr_mixes_inputs_and_outputs(self):
        self.port.write(CRL, 0x44444442, 4)  # only PA0 is an output
        self.port.write(ODR, 0b011, 4)
        self.port.inputs = 0b101
        self.assertEqual(self.port.read(IDR, 4), 0b101)

    def test_only_word_access(self):
        with self.assertRaises(BusFault):
            self.port.read(ODR, 1)

    def test_blink_firmware(self):
        machine = Machine(FIRMWARE)
        levels = []
        machine.gpio["C"].listeners.append(lambda port, pin, level: levels.append((pin, level)))
        self.assertTrue(machine.run(1000).halted)
        self.assertEqual(levels, [(13, 1), (13, 0)] * 3)


if __name__ == "__main__":
    unittest.main()
