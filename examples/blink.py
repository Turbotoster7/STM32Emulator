"""Blink the Blue Pill LED (PC13, active low). Run: python -m examples.blink"""

import struct

from stm32emu import Machine

CODE = (
    0x4807,  #       ldr  r0, =RCC_APB2ENR
    0x2110,  #       movs r1, #0x10        ; IOPCEN
    0x6001,  #       str  r1, [r0]
    0x4807,  #       ldr  r0, =GPIOC
    0x4907,  #       ldr  r1, =0x44244444  ; PC13 as 2 MHz push-pull output
    0x6041,  #       str  r1, [r0, #4]     ; CRH
    0x2220,  #       movs r2, #0x20
    0x0212,  #       lsls r2, r2, #8       ; 1 << 13
    0x2306,  #       movs r3, #6
    0x68C1,  # loop: ldr  r1, [r0, #12]    ; ODR
    0x4051,  #       eors r1, r2
    0x60C1,  #       str  r1, [r0, #12]
    0x3B01,  #       subs r3, #1
    0xD1FA,  #       bne  loop
    0xBE00,  #       bkpt
    0xBF00,  #       nop                   ; align the literals
)
LITERALS = (0x40021018, 0x40011000, 0x44244444)
FIRMWARE = struct.pack("<II16H3I", 0x20005000, 0x08000009, *CODE, *LITERALS)


def main():
    machine = Machine(FIRMWARE)
    machine.gpio["C"].listeners.append(
        lambda port, pin, level: print(
            f"step {machine.cpu.steps:3}: P{port}{pin} = {level}  LED {'off' if level else 'on'}"
        )
    )
    machine.run()


if __name__ == "__main__":
    main()
