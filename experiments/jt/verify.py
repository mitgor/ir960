"""Generate and run JT-specific instruction tests alongside the seven kernels."""

import hashlib
import json
from pathlib import Path
import sys

from bench import DST, Image, SRC
from ir960 import compile_one
from experiments.jt.fixtures import BRANCH, PACKED, SELECT


def generate(out, advanced=False):
    original = json.loads(Path("results/current.json").read_text())
    if (
        hashlib.sha256((out / "default.s").read_bytes()).hexdigest()
        != original["sha256"]["ir960.s"]
    ):
        raise ValueError("default assembly changed")
    lines = [".text", compile_one(PACKED, "packed", "pi", jt=True, jt_next=advanced)]
    lines.append(
        compile_one(
            BRANCH,
            "choose",
            "i",
            jt=True,
            jt_next=advanced,
            profile={"b0": {"b1": 1, "b2": 99}},
        )
    )
    for op in ("Slt", "Uge", "Eq"):
        name = "pick" + op
        select = SELECT.replace("Slt", op).replace("choose", name)
        boolean = select.replace("pick", "flag").replace(
            "  %3:i32 = Select %2, %0, %1\n  Ret %3", "  Ret %2"
        )
        lines.append(compile_one(select, name, "ii", jt=True, jt_next=advanced))
        lines.append(compile_one(boolean, "flag" + op, "ii", jt=True, jt_next=advanced))
    if advanced:
        ir = "func __ftl_export.zero(i64) -> i32 {\nb0:\n  %0:i64 = Arg #0\n  Store.i8 %0, 0\n"
        ir += "".join(
            f"  %{i}:i64 = Add %0, {i}\n  Store.i8 %{i}, 0\n" for i in range(1, 15)
        )
        zero = compile_one(ir + "  Ret 0\n}\n", "zero", "p", jt_next=True)
        assert "st " in zero and "stob " in zero
        lines.append(zero)
    (out / "probes.s").write_text("\n".join(lines) + "\n")


def verify(out, advanced=False):
    p = Image("probes", out)

    def run(name, *args):
        c = p.cpu
        c.r = [0] * 36
        c.r[1], c.r[31] = 0x300000, 0x300000 - 64
        c.r[16 : 16 + len(args)] = args
        c.run(p.sym["_" + name], 100)
        return c.r[16]

    for i in range(256):
        if run("packed", SRC, i) != p.cpu.mem[SRC + i] or run("choose", i) != (
            12 if i & 4 else 9
        ):
            raise ValueError(("packed or branch", i))
    limits = (0, 1, 31, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF)
    for x in limits:
        for y in limits:
            signed = (x ^ 0x80000000) < (y ^ 0x80000000)
            for op, result in (("Slt", signed), ("Uge", x >= y), ("Eq", x == y)):
                if (
                    run("pick" + op, x, y) != (x if result else y)
                    or run("flag" + op, x, y) != result
                ):
                    raise ValueError((op, x, y))
    if advanced:
        for i in range(16):
            addr = DST + 16 + i
            p.cpu.mem[addr - 1 : addr + 16] = b"\xaa" * 17
            run("zero", addr)
            assert p.cpu.mem[addr - 1 : addr + 16] == b"\xaa" + bytes(15) + b"\xaa"
        print("16 packed fill offsets including scalar tails verified")
    image = Image("ir960", out)
    expected = [
        access
        for i in range(0, 4096, 4)
        for access in ((0x90, SRC + i), (0x92, DST + i))
    ]
    for name in ("copy_page", "checked_page"):
        seen = []
        c = image.cpu
        c.trace_memory = lambda op, addr: seen.append((op, addr))
        c.r = [0] * 36
        c.r[1], c.r[31] = 0x300000, 0x300000 - 64
        c.r[16:19] = [DST, SRC, 0]
        c.run(image.sym["_" + name], 100000)
        if seen != expected:
            raise ValueError(f"{name} changed volatile access order, address or width")
    print("728 JT calls and 4,096 volatile accesses verified")


if __name__ == "__main__":
    (generate if "--generate" in sys.argv else verify)(
        Path(sys.argv[1]), "--jt-next" in sys.argv
    )
