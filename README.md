# STM32Emulator

A small emulator of the STM32F103C8 ("Blue Pill") written in plain Python, with
no dependencies. It loads a raw `.bin` image, boots it through the vector table
and runs it until it halts.

## Usage

```
python -m stm32emu firmware.bin
python -m stm32emu firmware.bin --max-steps 5000
```

When the program stops (`bkpt`, a branch to itself, or the step limit), the
registers and flags are printed.

## What works

- 64 KiB flash at `0x08000000` (also visible at `0x00000000`), 20 KiB SRAM at `0x20000000`
- the 16-bit Thumb instructions, with the exceptions below, and the 32-bit `BL`

## What does not work yet

- `IT` blocks, `SVC`, `CPS` and the hint instructions other than `NOP`
- 32-bit Thumb-2 instructions other than `BL`
- interrupts, SysTick and timing; instructions are counted, not cycles
- peripherals, so firmware that uses the HAL will stop with a bus fault

## Tests

```
python -m unittest
```
