"""Print a line over USART1. Run: python -m examples.hello"""

import struct

from stm32emu import Machine

CODE = (
    0x4807,  #       ldr  r0, =USART1
    0x2120,  #       movs r1, #0x20
    0x0209,  #       lsls r1, r1, #8       ; UE
    0x3108,  #       adds r1, #8           ; TE
    0x60C1,  #       str  r1, [r0, #12]    ; CR1
    0xA206,  #       adr  r2, text
    0x7811,  # loop: ldrb r1, [r2]
    0xB129,  #       cbz  r1, done
    0x6803,  # wait: ldr  r3, [r0]         ; SR
    0x061B,  #       lsls r3, r3, #24      ; TXE into the sign bit
    0xD5FC,  #       bpl  wait
    0x6041,  #       str  r1, [r0, #4]     ; DR
    0x3201,  #       adds r2, #1
    0xE7F7,  #       b    loop
    0xBE00,  # done: bkpt
    0xBF00,  #       nop                   ; align the literal
)
TEXT = b"Hello from USART1\n\0"
FIRMWARE = struct.pack("<II16HI", 0x20005000, 0x08000009, *CODE, 0x40013800) + TEXT


def main():
    machine = Machine(FIRMWARE)
    machine.usart[1].on_transmit = lambda byte: print(chr(byte), end="")
    machine.run()


if __name__ == "__main__":
    main()
