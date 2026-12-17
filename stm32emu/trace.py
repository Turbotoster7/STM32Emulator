from .cpu import PC

REGISTER_NAMES = [f"r{i}" for i in range(13)] + ["sp", "lr", "pc"]


def traced_step(cpu, write=print):
    """Run one step and write its address, opcode and register changes."""
    before = cpu.r[:]
    opcode = cpu.bus.read(before[PC], 2)
    cpu.step()
    changes = " ".join(
        f"{name}={new:08x}"
        for name, old, new in zip(REGISTER_NAMES[:PC], before, cpu.r)
        if old != new
    )
    write(f"{before[PC]:08x}: {opcode:04x}  {changes}".rstrip())
