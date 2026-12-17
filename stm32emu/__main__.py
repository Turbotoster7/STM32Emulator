import argparse
import sys
from pathlib import Path

from .bus import BusFault
from .cpu import UndefinedInstruction
from .loader import load
from .machine import Machine
from .trace import REGISTER_NAMES, traced_step


def print_registers(cpu):
    for i in range(0, 16, 4):
        print("  ".join(f"{REGISTER_NAMES[j]:>3}={cpu.r[j]:08x}" for j in range(i, i + 4)))
    print(f"N={cpu.n:d} Z={cpu.z:d} C={cpu.c:d} V={cpu.v:d}")


def memory_range(text):
    """Parse ADDRESS:LENGTH, where both accept hex with 0x."""
    address, _, length = text.partition(":")
    return int(address, 0), int(length or "16", 0)


def print_memory(bus, address, length):
    for start in range(address, address + length, 16):
        row = [bus.read(a, 1) for a in range(start, min(start + 16, address + length))]
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in row)
        print(f"{start:08x}: {bytes(row).hex(' '):<47}  {text}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="stm32emu",
        description="Run an STM32F103 firmware image and print the final registers.",
    )
    parser.add_argument("firmware", type=Path, help=".bin linked at 0x08000000, or .hex")
    parser.add_argument("--max-steps", type=int, default=1_000_000)
    parser.add_argument("--dump", type=memory_range, action="append", default=[],
                        metavar="ADDRESS:LENGTH", help="print memory when done (repeatable)")
    parser.add_argument("--trace", action="store_true", help="print every instruction")
    parser.add_argument("--input", default="", metavar="TEXT", help="text to send to USART1")
    args = parser.parse_args(argv)

    machine = Machine(load(args.firmware))
    cpu = machine.cpu
    for port in machine.usart.values():
        port.on_transmit = lambda byte: print(chr(byte), end="", flush=True)
    machine.usart[1].feed(args.input.encode())
    status = 0
    try:
        machine.run(args.max_steps, (lambda: traced_step(cpu)) if args.trace else None)
        print(f"{'halted' if cpu.halted else 'step limit reached'} after {cpu.steps} steps")
    except (BusFault, UndefinedInstruction) as error:
        print(f"{type(error).__name__} after {cpu.steps} steps: {error}")
        status = 1
    print_registers(cpu)
    for address, length in args.dump:
        print_memory(machine.bus, address, length)
    return status


if __name__ == "__main__":
    sys.exit(main())
