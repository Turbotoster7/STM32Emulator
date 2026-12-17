"""Cortex-M core: most 16-bit Thumb instructions, plus BL, MRS, MSR and the barriers."""

from .bus import BusFault
from .nvic import SystemControl

MASK = 0xFFFFFFFF
SP, LR, PC = 13, 14, 15
LSL, LSR, ASR, ROR = range(4)
SVCALL = 11


class UndefinedInstruction(Exception):
    pass


def signed(value, bits):
    return value - (1 << bits) if value >> (bits - 1) else value


class CPU:
    def __init__(self, bus):
        self.bus = bus
        self.r = [0] * 16
        self.n = self.z = self.c = self.v = False
        self.primask = False
        self.it = 0  # ITSTATE: condition and remaining mask
        self.active = []  # numbers of the running exceptions, innermost last
        self.nvic = SystemControl(self.active)
        self.tickers = [self.nvic.tick]  # called after every instruction
        self.halted = False
        self.steps = 0

    def reset(self):
        """Load SP and PC from the vector table, like the hardware does."""
        self.r = [0] * 16
        self.n = self.z = self.c = self.v = False
        self.primask = False
        self.it = 0
        self.active.clear()
        self.nvic.reset()
        self.r[SP] = self.bus.read(0) & ~3
        self.r[PC] = self.bus.read(4) & ~1
        self.halted = False
        self.steps = 0

    def step(self):
        if self.nvic.pending and not self.primask:
            number = self.nvic.next_exception()
            if number:
                self.enter_exception(number)
        address = self.r[PC]
        op = self.bus.read(address, 2)
        self.r[PC] = address + 2
        try:
            if self.it:
                self._execute_in_it_block(op, address)
            else:
                self._execute(op, address)
        except Exception:
            self.r[PC] = address  # leave PC at the failing instruction
            raise
        self.steps += 1
        for tick in self.tickers:
            tick()
        # Only an interrupt can get the CPU out of a branch to itself.
        if self.r[PC] == address and (self.primask or not self.nvic.can_interrupt()):
            self.halted = True

    def _execute_in_it_block(self, op, address):
        condition = self.it >> 4
        self.it = self.it & 0xE0 | (self.it & 0xF) << 1 if self.it & 7 else 0
        if not self._condition(condition):
            if op >> 11 > 0b11100:  # skip the second half as well
                self.r[PC] += 2
            return
        flags = self.n, self.z, self.c, self.v
        self._execute(op, address)
        # Everything that sets flags is below 0x4400, except CMP with high
        # registers. In an IT block only CMP, CMN and TST still set them.
        compare = op >> 11 == 0b00101 or op >> 6 in (0x108, 0x10A, 0x10B)
        if op < 0x4400 and not compare:
            self.n, self.z, self.c, self.v = flags

    # --- exceptions --------------------------------------------------------

    def enter_exception(self, number):
        r = self.r
        vector = self.bus.read(self.nvic.vtor + 4 * number)
        if not vector & 1:
            raise BusFault(f"no handler for exception {number}")
        padding = r[SP] >> 2 & 1  # frames are aligned to 8 bytes
        psr = (self._flags() | (self.it & 3) << 25 | 1 << 24
               | (self.it >> 2) << 10 | padding << 9 | self._current_exception())
        r[SP] = r[SP] - 32 - 4 * padding & MASK
        for i, value in enumerate((*r[:4], r[12], r[LR], r[PC], psr)):
            self.bus.write(r[SP] + 4 * i, value)
        r[LR] = 0xFFFFFFF1 if self.active else 0xFFFFFFF9
        r[PC] = vector & ~1
        self.it = 0
        self.active.append(number)
        self.nvic.pending.discard(number)

    def _leave_exception(self):
        r = self.r
        frame = [self.bus.read(r[SP] + 4 * i) for i in range(8)]
        r[:4] = frame[:4]
        r[12], r[LR], r[PC], psr = frame[4:]
        r[SP] = r[SP] + 32 + 4 * (psr >> 9 & 1) & MASK
        self._set_flags(psr)
        self.it = (psr >> 10 & 0x3F) << 2 | psr >> 25 & 3
        self.active.pop()

    def _branch_exchange(self, value):
        if self.active and value >> 4 == 0xFFFFFFF:
            self._leave_exception()
        else:
            self.r[PC] = value & ~1

    def _current_exception(self):
        return self.active[-1] if self.active else 0

    def _flags(self):
        return self.n << 31 | self.z << 30 | self.c << 29 | self.v << 28

    def _set_flags(self, value):
        self.n, self.z, self.c, self.v = (bool(value >> bit & 1) for bit in (31, 30, 29, 28))

    # --- helpers -----------------------------------------------------------

    def _nz(self, result):
        self.n = bool(result >> 31)
        self.z = result == 0
        return result

    def _add(self, a, b, carry=0):
        total = a + b + carry
        result = total & MASK
        self.c = total > MASK
        self.v = bool((~(a ^ b) & (a ^ result)) >> 31 & 1)
        return self._nz(result)

    def _sub(self, a, b, carry=1):
        return self._add(a, ~b & MASK, carry)

    def _shift(self, kind, value, amount):
        if amount:
            if kind == LSL:
                wide = value << amount
                self.c, value = bool(wide >> 32 & 1), wide & MASK
            elif kind == ROR:
                amount %= 32
                value = (value >> amount | value << (32 - amount)) & MASK
                self.c = bool(value >> 31)
            else:
                source = signed(value, 32) if kind == ASR else value
                self.c = bool(source >> (amount - 1) & 1)
                value = source >> amount & MASK
        return self._nz(value)

    def _condition(self, cond):
        n, z, c, v = self.n, self.z, self.c, self.v
        base = (z, c, n, v, c and not z, n == v, n == v and not z)[cond >> 1]
        return base != bool(cond & 1)

    def _transfer(self, load, reg, address, size):
        if load:
            self.r[reg] = self.bus.read(address, size)
        else:
            self.bus.write(address, self.r[reg], size)

    # --- decoder -----------------------------------------------------------

    def _execute(self, op, address):
        r = self.r
        pc = address + 4  # reading PC gives the instruction address + 4
        rd, rn, imm5, imm8 = op & 7, op >> 3 & 7, op >> 6 & 31, op & 0xFF
        rx = op >> 8 & 7
        load = bool(op & 0x800)

        if op >> 11 == 0b00011:  # ADDS/SUBS with register or imm3
            operand = imm5 & 7 if op & 0x400 else r[imm5 & 7]
            r[rd] = (self._sub if op & 0x200 else self._add)(r[rn], operand)
        elif op >> 13 == 0b000:  # LSLS/LSRS/ASRS by immediate
            kind = op >> 11
            amount = imm5 if imm5 or kind == LSL else 32
            r[rd] = self._shift(kind, r[rn], amount)
        elif op >> 13 == 0b001:  # MOVS/CMP/ADDS/SUBS imm8
            kind = op >> 11 & 3
            if kind == 0:
                r[rx] = self._nz(imm8)
            elif kind == 1:
                self._sub(r[rx], imm8)
            elif kind == 2:
                r[rx] = self._add(r[rx], imm8)
            else:
                r[rx] = self._sub(r[rx], imm8)
        elif op >> 10 == 0b010000:
            self._alu(op >> 6 & 15, rd, rn)
        elif op >> 10 == 0b010001:
            self._high_register(op, pc)
        elif op >> 11 == 0b01001:  # LDR literal
            r[rx] = self.bus.read((pc & ~3) + imm8 * 4)
        elif op >> 12 == 0b0101:  # load/store with register offset
            kind = op >> 9 & 7
            size = (4, 2, 1, 1, 4, 2, 1, 2)[kind]
            self._transfer(kind >= 3, rd, r[rn] + r[imm5 & 7] & MASK, size)
            if kind in (3, 7):  # LDRSB/LDRSH
                r[rd] = signed(r[rd], size * 8) & MASK
        elif op >> 13 == 0b011:  # LDR/STR/LDRB/STRB imm5
            size = 1 if op & 0x1000 else 4
            self._transfer(load, rd, r[rn] + imm5 * size & MASK, size)
        elif op >> 12 == 0b1000:  # LDRH/STRH imm5
            self._transfer(load, rd, r[rn] + imm5 * 2 & MASK, 2)
        elif op >> 12 == 0b1001:  # LDR/STR relative to SP
            self._transfer(load, rx, r[SP] + imm8 * 4 & MASK, 4)
        elif op >> 12 == 0b1010:  # ADR / ADD Rd, SP, #imm
            r[rx] = (r[SP] if load else pc & ~3) + imm8 * 4 & MASK
        elif op >> 8 == 0xB0:  # ADD/SUB SP, #imm
            offset = (op & 0x7F) * 4
            r[SP] = r[SP] + (-offset if op & 0x80 else offset) & MASK
        elif op & 0xFE00 == 0xB400:  # PUSH
            regs = [i for i in range(8) if op >> i & 1] + [LR] * (op >> 8 & 1)
            r[SP] = r[SP] - 4 * len(regs) & MASK
            for i, reg in enumerate(regs):
                self.bus.write(r[SP] + 4 * i, r[reg])
        elif op & 0xFE00 == 0xBC00:  # POP
            regs = [i for i in range(8) if op >> i & 1] + [PC] * (op >> 8 & 1)
            for reg in regs:
                value = self.bus.read(r[SP])
                r[SP] = r[SP] + 4 & MASK
                if reg == PC:
                    self._branch_exchange(value)
                else:
                    r[reg] = value
        elif op >> 8 == 0xB2:  # SXTH/SXTB/UXTH/UXTB
            bits = 8 if op & 0x40 else 16
            value = r[rn] & (1 << bits) - 1
            r[rd] = value if op & 0x80 else signed(value, bits) & MASK
        elif op >> 8 == 0xBA and op >> 6 & 3 != 2:  # REV/REV16/REVSH
            self._reverse(op >> 6 & 3, rd, rn)
        elif op & 0xF500 == 0xB100:  # CBZ/CBNZ
            if (r[rd] != 0) == load:
                r[PC] = pc + ((op >> 9 & 1) << 6 | (op >> 3 & 31) << 1) & MASK
        elif op >> 12 == 0b1100:  # LDM/STM
            self._multiple(load, rx, [i for i in range(8) if op >> i & 1])
        elif op & 0xFFEF == 0xB662:  # CPSIE/CPSID i
            self.primask = bool(op & 0x10)
        elif op >> 8 == 0xBE:  # BKPT
            self.halted = True
        elif op >> 8 == 0xBF:
            if op & 15:  # IT
                self.it = op & 0xFF
            elif op > 0xBF40:  # NOP, YIELD, WFE, WFI and SEV do nothing
                raise UndefinedInstruction(f"{op:#06x} at {address:#010x}")
        elif op >> 12 == 0b1101 and op >> 8 & 15 < 14:  # B<cond>
            if self._condition(op >> 8 & 15):
                r[PC] = pc + signed(imm8, 8) * 2 & MASK
        elif op >> 8 == 0xDF:  # SVC
            self.enter_exception(SVCALL)
        elif op >> 11 == 0b11100:  # B
            r[PC] = pc + signed(op & 0x7FF, 11) * 2 & MASK
        elif op >> 11 == 0b11110:
            self._long(op, address)
        else:
            raise UndefinedInstruction(f"{op:#06x} at {address:#010x}")

    def _alu(self, kind, rd, rm):
        r = self.r
        a, b = r[rd], r[rm]
        if kind in (2, 3, 4, 7):
            shift = {2: LSL, 3: LSR, 4: ASR, 7: ROR}[kind]
            r[rd] = self._shift(shift, a, b & 0xFF)
        elif kind == 5:
            r[rd] = self._add(a, b, self.c)
        elif kind == 6:
            r[rd] = self._sub(a, b, self.c)
        elif kind == 8:  # TST
            self._nz(a & b)
        elif kind == 9:  # RSBS Rd, Rm, #0
            r[rd] = self._sub(0, b)
        elif kind == 10:  # CMP
            self._sub(a, b)
        elif kind == 11:  # CMN
            self._add(a, b)
        else:
            results = {0: a & b, 1: a ^ b, 12: a | b, 13: a * b, 14: a & ~b, 15: ~b}
            r[rd] = self._nz(results[kind] & MASK)

    def _reverse(self, kind, rd, rm):
        data = self.r[rm].to_bytes(4, "little")
        if kind == 0:  # REV
            self.r[rd] = int.from_bytes(data, "big")
        elif kind == 1:  # REV16
            self.r[rd] = int.from_bytes(data[2:], "big") << 16 | int.from_bytes(data[:2], "big")
        else:  # REVSH
            self.r[rd] = int.from_bytes(data[:2], "big", signed=True) & MASK

    def _multiple(self, load, rn, regs):
        address = self.r[rn]
        end = address + 4 * len(regs) & MASK
        for i, reg in enumerate(regs):
            self._transfer(load, reg, address + 4 * i & MASK, 4)
        if not (load and rn in regs):  # a loaded base register wins
            self.r[rn] = end

    def _high_register(self, op, pc):
        r = self.r
        kind, rm, rd = op >> 8 & 3, op >> 3 & 15, op & 7 | op >> 4 & 8
        value = pc if rm == PC else r[rm]
        if kind == 3:  # BX/BLX
            if op & 0x80:
                r[LR] = pc - 2 | 1
            self._branch_exchange(value)
        elif kind == 1:
            self._sub(r[rd], value)
        else:
            if kind == 0:
                value = (pc if rd == PC else r[rd]) + value & MASK
            r[rd] = value & ~1 if rd == PC else value

    def _long(self, op, address):
        low = self.bus.read(address + 2, 2)
        self.r[PC] = address + 4
        if low & 0xD000 == 0xD000:
            self._branch_link(op, low, address)
        elif op == 0xF3BF and low >> 4 in (0x8F4, 0x8F5, 0x8F6):  # DSB/DMB/ISB
            pass
        elif op == 0xF3EF and low >> 12 == 8:  # MRS
            self.r[low >> 8 & 15] = self._read_special(low & 0xFF)
        elif op >> 4 == 0xF38 and low >> 8 == 0x88:  # MSR
            self._write_special(low & 0xFF, self.r[op & 15])
        else:
            raise UndefinedInstruction(f"{op:#06x} {low:#06x} at {address:#010x}")

    def _read_special(self, number):
        if number < 8:  # combinations of APSR, IPSR and EPSR (reads as zero)
            flags = 0 if number & 4 else self._flags()
            return flags | (self._current_exception() if number & 1 else 0)
        if number == 8:  # MSP
            return self.r[SP]
        if number == 16:
            return int(self.primask)
        raise UndefinedInstruction(f"MRS from special register {number}")

    def _write_special(self, number, value):
        if number < 4:
            self._set_flags(value)
        elif number == 8:
            self.r[SP] = value & ~3
        elif number == 16:
            self.primask = bool(value & 1)
        else:
            raise UndefinedInstruction(f"MSR to special register {number}")

    def _branch_link(self, op, low, address):
        s = op >> 10 & 1
        i1 = 1 ^ (low >> 13 & 1) ^ s
        i2 = 1 ^ (low >> 11 & 1) ^ s
        offset = (s << 24 | i1 << 23 | i2 << 22
                  | (op & 0x3FF) << 12 | (low & 0x7FF) << 1)
        self.r[LR] = address + 4 | 1
        self.r[PC] = address + 4 + signed(offset, 25) & MASK
