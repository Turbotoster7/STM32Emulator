import contextlib
import io
import struct
import tempfile
import unittest
from pathlib import Path

from examples.hello import FIRMWARE as HELLO
from stm32emu.__main__ import main


def firmware(*code):
    return struct.pack(f"<II{len(code)}H", 0x20005000, 0x08000009, *code)


class CliTest(unittest.TestCase):
    def run_cli(self, data, *options, name="firmware.bin"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name
            path.write_bytes(data)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                status = main([str(path), *options])
        return status, output.getvalue()

    def test_normal_run(self):
        status, output = self.run_cli(firmware(0x2005, 0xBE00))
        self.assertEqual(status, 0)
        self.assertIn("halted after 2 steps", output)
        self.assertIn("r0=00000005", output)

    def test_fault_reports_failing_instruction(self):
        status, output = self.run_cli(firmware(0x2005, 0xDE00))
        self.assertEqual(status, 1)
        self.assertIn("UndefinedInstruction after 1 steps", output)
        self.assertIn("pc=0800000a", output)

    def test_memory_dump(self):
        _, output = self.run_cli(firmware(0xBE00, 0x4948), "--dump", "0x08000008:4")
        self.assertIn("08000008: 00 be 48 49", output)
        self.assertTrue(output.endswith("..HI\n"))

    def test_trace(self):
        _, output = self.run_cli(firmware(0x2005, 0xBE00), "--trace")
        self.assertEqual(
            output.splitlines()[:2], ["08000008: 2005  r0=00000005", "0800000a: be00"]
        )

    def test_serial_output_is_printed(self):
        _, output = self.run_cli(HELLO)
        self.assertTrue(output.startswith("Hello from USART1\nhalted"))


if __name__ == "__main__":
    unittest.main()
