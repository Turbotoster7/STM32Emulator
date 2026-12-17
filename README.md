# STM32Emulator

A small emulator of the STM32F103C8 ("Blue Pill") written in plain Python, with
no dependencies. It loads a raw `.bin` or Intel HEX image, boots it through the vector table
and runs it until it halts.

## Usage

```
python -m stm32emu firmware.bin
python -m stm32emu firmware.hex
python -m stm32emu firmware.bin --max-steps 5000
python -m stm32emu firmware.bin --dump 0x20000000:64
python -m stm32emu firmware.bin --trace
python -m stm32emu firmware.bin --input "text for USART1"
```

After `pip install .` the same command is available as `stm32emu`.

When the program stops (`bkpt`, a branch to itself, or the step limit), the
registers and flags are printed. If the firmware faults, the reason is printed
too, `pc` is left at the failing instruction and the exit code is 1.

Whatever the firmware sends over a USART is printed. Two small examples toggle the
LED on PC13 and write a line to USART1:

```
python -m examples.blink
python -m examples.hello
```

## What works

- 64 KiB flash at `0x08000000` (also visible at `0x00000000`), 20 KiB SRAM at `0x20000000`
- the 16-bit Thumb instructions, with the exceptions below, and the
  32-bit `BL`, `MRS`, `MSR`, `DMB`, `DSB` and `ISB`
- exception entry and return, with `SVC`
- the NVIC with priorities and preemption, PendSV, and a movable vector table
- SysTick, and the time base of TIM2, 3 and 4 with update interrupts
- GPIO ports A, B and C, with a callback when an output pin changes
- USART1, 2 and 3, polled
- RCC ready flags and clock switch status, so clock setup loops finish

## What does not work yet

- `WFI` and `WFE` do not wait, and FAULTMASK and BASEPRI are missing
- other 32-bit Thumb-2 instructions, and the process stack pointer
- real timing: every instruction counts as one clock cycle
- other peripherals; enabling or disabling a peripheral clock has no effect

## Tests

```
python -m unittest
```
