import argparse
from pathlib import Path

from .machine import Machine


def main():
    parser = argparse.ArgumentParser(
        prog="stm32emu",
        description="Run a raw STM32F103 firmware image and print the final registers.",
    )
    parser.add_argument("firmware", type=Path, help="raw .bin image linked at 0x08000000")
    parser.add_argument("--max-steps", type=int, default=1_000_000)
    args = parser.parse_args()

    cpu = Machine(args.firmware.read_bytes()).run(args.max_steps)
    print(f"{'halted' if cpu.halted else 'step limit reached'} after {cpu.steps} steps")
    names = [f"r{i}" for i in range(13)] + ["sp", "lr", "pc"]
    for i in range(0, 16, 4):
        print("  ".join(f"{names[j]:>3}={cpu.r[j]:08x}" for j in range(i, i + 4)))
    print(f"N={cpu.n:d} Z={cpu.z:d} C={cpu.c:d} V={cpu.v:d}")


if __name__ == "__main__":
    main()
