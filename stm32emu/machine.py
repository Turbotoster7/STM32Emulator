"""Memory map of an STM32F103C8 (64 KiB flash, 20 KiB SRAM)."""

from .bus import Bus, Memory
from .cpu import CPU
from .gpio import GPIO
from .rcc import RCC
from .timer import Timer
from .usart import USART

FLASH_BASE, FLASH_SIZE = 0x08000000, 64 * 1024
SRAM_BASE, SRAM_SIZE = 0x20000000, 20 * 1024
RCC_BASE = 0x40021000
SYSTEM_CONTROL_BASE = 0xE000E000
FLASH_REGISTERS_BASE = 0x40022000
GPIO_BASES = {"A": 0x40010800, "B": 0x40010C00, "C": 0x40011000}
TIMERS = {2: (0x40000000, 28), 3: (0x40000400, 29), 4: (0x40000800, 30)}  # base, IRQ
USART_BASES = {1: 0x40013800, 2: 0x40004400, 3: 0x40004800}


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
        self.bus.attach(RCC_BASE, 0x400, RCC())
        self.bus.attach(FLASH_REGISTERS_BASE, 0x400, Memory(0x400))  # storage only
        self.gpio = {name: GPIO(name) for name in GPIO_BASES}
        for name, base in GPIO_BASES.items():
            self.bus.attach(base, 0x400, self.gpio[name])
        self.usart = {number: USART() for number in USART_BASES}
        for number, base in USART_BASES.items():
            self.bus.attach(base, 0x400, self.usart[number])
        self.cpu = CPU(self.bus)
        self.bus.attach(SYSTEM_CONTROL_BASE, 0x1000, self.cpu.nvic)
        self.timer = {}
        for number, (base, irq) in TIMERS.items():
            self.timer[number] = Timer(lambda irq=irq: self.cpu.nvic.request(irq))
            self.bus.attach(base, 0x400, self.timer[number])
            self.cpu.tickers.append(self.timer[number].tick)
        self.cpu.reset()

    def run(self, max_steps=1_000_000, step=None):
        step = step or self.cpu.step
        while not self.cpu.halted and self.cpu.steps < max_steps:
            step()
        return self.cpu
