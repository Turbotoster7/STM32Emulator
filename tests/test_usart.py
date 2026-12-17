import unittest

from examples.hello import FIRMWARE
from stm32emu import Machine
from stm32emu.usart import CR1, DR, TE, UE, USART


class UsartTest(unittest.TestCase):
    def test_hello_firmware(self):
        machine = Machine(FIRMWARE)
        sent = bytearray()
        machine.usart[1].on_transmit = sent.append
        self.assertTrue(machine.run(1000).halted)
        self.assertEqual(sent, b"Hello from USART1\n")

    def test_disabled_transmitter_sends_nothing(self):
        port, sent = USART(), bytearray()
        port.on_transmit = sent.append
        port.write(DR, 65, 4)
        port.write(CR1, UE | TE, 4)
        port.write(DR, 66, 4)
        self.assertEqual(sent, b"B")


if __name__ == "__main__":
    unittest.main()
