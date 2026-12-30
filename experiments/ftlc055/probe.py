"""Small C-to-i960 tests independent of the pinned application hashes."""

import hashlib
import struct
import sys
from pathlib import Path

from bench import DST, MASK, Image, blank
from ir960 import compile_one
from modules import Module, definition

# Exercise an explicit low-word loop even if the C frontend folds it away.
LOW = """func low(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i64 = ZExt %0
  Br b1
b1:
  %3:i64 = Phi [b0: %2], [b1: %4]
  %5:i32 = Phi [b0: %1], [b1: %6]
  %4:i64 = Mul %3, 5
  %6:i32 = Sub %5, 1
  %7:i32 = Ne %6, 0
  CondBr %7, b1, b2
b2:
  %8:i32 = Trunc %4
  Ret %8
}"""


def lower(out, factor):
    ir = (out / f"probe.{factor}.ir").read_text()

    def compile_body(name, abi):
        body = definition(ir, name)
        digest = hashlib.sha256(body.encode()).hexdigest()
        return Module(jt=True).compile(
            body,
            name,
            abi,
            digest,
            {"target": ("i", "i32"), "use": ("i", "i32"), "touch": ("i", "i32")},
            {},
        )

    try:
        compile_body("local", "i")
    except ValueError as exc:
        assert "live local frame" in str(exc), exc
    else:
        raise AssertionError("dangling frame pointer")
    assert "Call @callback " in definition(ir, "apply")
    assert "__ftl_weak.optional." in definition(ir, "use_optional")
    try:
        compile_body("use_optional", "i")
    except ValueError as exc:
        assert "weak" in str(exc)
    else:
        raise AssertionError("unresolved weak reference")
    asm = [".text"]
    for name, abi in [
        ("forward", "i"),
        ("clear", "p"),
        ("countdown", "i"),
        ("effect", "ip"),
        ("join", "ii"),
        ("external", ""),
        ("after", "pi"),
        ("bounded", "ii"),
        ("repeated", "i"),
        ("nested_clear", "p"),
        ("bits_clear", "p"),
    ]:
        s = compile_body(name, abi)
        if name == "forward":
            assert "MustTail @target" in definition(ir, name) and "bx _target" in s
        if name == "clear":
            assert s.count("stob ") == 7
        asm.append(s)
    asm.append(compile_one(LOW, "low", "ii", internal=True, jt=True))
    (out / f"probe.{factor}.s").write_text("\n".join(asm) + "\n")


def run(out, factor):
    image = Image(f"probe.{factor}", out)
    image.execute("forward", [100000], 0, blank)
    assert image.cpu.maxdepth == image.cpu.calls == 0
    for x in (0, 1, 2, 4, 5, 0x7FFFFFFF, 0x80000000, MASK):
        y = x * x
        image.execute("repeated", [x], (y + (y ^ x)) & MASK, blank)
        signed = x if x < 2**31 else x - 2**32
        for n in (0, 1, 3, 4, 7, 8, 9, 16):
            expected = sum(max(-(2**31), signed - i) for i in range(n)) & MASK
            image.execute("bounded", [x, n], expected, blank)
        image.execute("countdown", [x], (5 * x - 10) & MASK, blank)
        for n in (1, 2, 7, 8, 9, 16, 31):
            a, b = 1, 2
            for _ in range(n):
                a, b = b, (a + x) & MASK
            image.execute("join", [n, x], (16 * a + b) & MASK, blank)
            image.execute("low", [x, n], (x * 5**n) & MASK, blank)
    image.execute("external", [], 311, blank)
    image.execute("effect", [0, DST], 0, blank)
    data = bytearray(blank)
    struct.pack_into("<I", data, 16, 0xA5A5A5A6)
    image.execute("effect", [1, DST], 0xA5A5A5A6, data)
    data = bytearray(blank)
    data[25:32] = bytes(7)
    image.execute("clear", [DST], 16, data)
    data[33:48] = bytes(15)
    image.execute("nested_clear", [DST], 32, data)
    data = bytearray(blank)
    mask = (out / "mask.bin").read_bytes()[:4]
    assert mask == bytes([103, 0, 0, 0]), mask
    data[16:20] = bytes(0xA5 & m for m in mask)
    image.execute("bits_clear", [DST], 4, data)
    data = bytearray(blank)
    struct.pack_into("<I", data, 16, 13)
    image.execute("after", [DST, 7], 20, data)
    print(f"Unroll {factor} passed including 100,000 tail transfers")


if __name__ == "__main__":
    {"lower": lower, "run": run}[sys.argv[1]](Path(sys.argv[2]), sys.argv[3])
