"""System control space: NVIC, priorities, VTOR and the pending bits in ICSR.

Priority grouping is not implemented: all four priority bits are for preemption.
"""

from .bus import BusFault
from .systick import CALIB, CTRL, SysTick

PENDSV, SYSTICK = 14, 15
IRQ_COUNT = 43
MASK = 0xFFFFFFFF
ISER, ICER, ISPR, ICPR, IPR = 0x100, 0x180, 0x200, 0x280, 0x400
CPUID, ICSR, VTOR, SHPR = 0xD00, 0xD04, 0xD08, 0xD18


class SystemControl:
    def __init__(self, active):
        self.active = active  # shared with the CPU
        self.reset()

    def reset(self):
        self.vtor = 0
        self.enabled = 0  # one bit per IRQ
        self.pending = set()  # exception numbers, so IRQ 0 is 16
        self.priority = [0] * (16 + IRQ_COUNT)
        self.storage = {}  # registers without behaviour
        self.systick = SysTick(lambda: self.pending.add(SYSTICK))

    def tick(self):
        self.systick.tick()

    def request(self, irq):
        """Pend an IRQ whose line is high, unless its handler is already running."""
        if 16 + irq not in self.active:
            self.pending.add(16 + irq)

    def can_interrupt(self):
        return bool(self.enabled or self.pending or self.systick.control & 3 == 3)

    def next_exception(self):
        """Return the pending exception that may preempt the current code, if any."""
        ready = [
            (self.priority[number], number)
            for number in self.pending
            if number < 16 or self.enabled >> (number - 16) & 1
        ]
        if not ready:
            return None
        level, number = min(ready)
        if self.active and level >= min(self.priority[n] for n in self.active):
            return None
        return number

    @staticmethod
    def _priority_index(offset):
        if SHPR <= offset < SHPR + 12:
            return offset - SHPR + 4
        if IPR <= offset < IPR + IRQ_COUNT:
            return offset - IPR + 16
        return None

    def read(self, offset, size):
        index = self._priority_index(offset)
        if index is not None:
            return int.from_bytes(bytes(self.priority[index:index + size]), "little")
        self._check(offset, size)
        bank, shift = offset & ~0x7F, (offset & 0x7F) * 8
        if bank in (ISER, ICER):
            return self.enabled >> shift & MASK
        if bank in (ISPR, ICPR):
            return sum(1 << (n - 16) for n in self.pending if n >= 16) >> shift & MASK
        if CTRL <= offset <= CALIB:
            return self.systick.read(offset)
        if offset == CPUID:
            return 0x411FC231  # Cortex-M3 r1p1
        if offset == ICSR:
            return ((PENDSV in self.pending) << 28 | (SYSTICK in self.pending) << 26
                    | (self.active[-1] if self.active else 0))
        if offset == VTOR:
            return self.vtor
        return self.storage.get(offset, 0)

    def write(self, offset, value, size):
        index = self._priority_index(offset)
        if index is not None:
            for i in range(index, min(index + size, len(self.priority))):
                self.priority[i] = value >> 8 * (i - index) & 0xF0
            return
        self._check(offset, size)
        bank, shift = offset & ~0x7F, (offset & 0x7F) * 8
        bits = value << shift & (1 << IRQ_COUNT) - 1
        numbers = {16 + i for i in range(IRQ_COUNT) if bits >> i & 1}
        if bank == ISER:
            self.enabled |= bits
        elif bank == ICER:
            self.enabled &= ~bits
        elif bank == ISPR:
            self.pending |= numbers
        elif bank == ICPR:
            self.pending -= numbers
        elif CTRL <= offset <= CALIB:
            self.systick.write(offset, value)
        elif offset == ICSR:
            for number, set_bit in ((PENDSV, 28), (SYSTICK, 26)):
                if value >> set_bit & 1:
                    self.pending.add(number)
                elif value >> (set_bit - 1) & 1:
                    self.pending.discard(number)
        elif offset == VTOR:
            self.vtor = value & 0x3FFFFF80
        elif offset != CPUID:
            self.storage[offset] = value

    @staticmethod
    def _check(offset, size):
        if size != 4 or offset % 4:
            raise BusFault(f"bad {size}-byte access to system control offset {offset:#x}")
