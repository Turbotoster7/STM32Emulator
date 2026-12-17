"""Memory map of an STM32F103C8 (64 KiB flash, 20 KiB SRAM)."""

from .bus import Bus, Memory
from .cpu import CPU

FLASH_BASE, FLASH_SIZE = 0x08000000, 64 * 1024
SRAM_BASE, SRAM_SIZE = 0x20000000, 20 * 1024


class Machine:
    def __init__(self, firmware):
        if len(firmware) > FLASH_SIZE:
            raise ValueError(f"firmware does not fit in {FLASH_SIZE} bytes of flash")
        self.bus = Bus()
        self.flash = Memory(FLASH_SIZE, writable=False)
        self.flash.data[:len(firmware)] = firmware
        self.sram = Memory(SRAM_SIZE)
        self.bus.attach(0x00000000, FLASH_SIZE, self.flash)  # boot alias
        self.bus.attach(FLASH_BASE, FLASH_SIZE, self.flash)
        self.bus.attach(SRAM_BASE, SRAM_SIZE, self.sram)
        self.cpu = CPU(self.bus)
        self.cpu.reset()

    def run(self, max_steps=1_000_000):
        while not self.cpu.halted and self.cpu.steps < max_steps:
            self.cpu.step()
        return self.cpu
