"""SysTick: a 24-bit down counter. One instruction counts as one clock."""

CTRL, LOAD, VAL, CALIB = 0x10, 0x14, 0x18, 0x1C


class SysTick:
    def __init__(self, interrupt):
        self.interrupt = interrupt
        self.control = self.reload = self.value = 0
        self.reached_zero = False

    def tick(self):
        if not self.control & 1:
            return
        if self.value == 0:
            self.value = self.reload
            return
        self.value -= 1
        if self.value == 0:
            self.reached_zero = True
            if self.control & 2:
                self.interrupt()

    def read(self, offset):
        if offset == CTRL:  # reading clears COUNTFLAG
            flag, self.reached_zero = self.reached_zero, False
            return self.control | flag << 16
        return {LOAD: self.reload, VAL: self.value}.get(offset, 0)

    def write(self, offset, value):
        if offset == CTRL:
            self.control = value & 7
        elif offset == LOAD:
            self.reload = value & 0xFFFFFF
        elif offset == VAL:  # any write clears the counter
            self.value = 0
            self.reached_zero = False
