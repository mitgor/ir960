"""Regression cases for the 0.5.5 text boundary."""

import hashlib
import unittest

from experiments.ftlc055.probe import LOW
from experiments.ftlc055.record import passes
from ir960 import compile_one
from modules import Module, definition

TAIL = """func f(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i32 = MustTail @other %1, %0
  Ret %2
}"""


class Port(unittest.TestCase):
    def tail(self, body):
        return compile_one(
            body, "f", "ii", True, {"other": "ii", "setjmp": "i"}, jt=True
        )

    def test_fps_gate(self):
        old = {"frames": 413, "median_host_fps": 90.5, "median_steps": 290081}
        self.assertTrue(passes(old, old))
        for change in (
            {"frames": 412},
            {"median_host_fps": 90.49, "median_steps": 280000},
            {"median_steps": 300000},
        ):
            self.assertFalse(passes({**old, **change}, old))

    def test_tail_permutation(self):
        asm = self.tail(TAIL)
        self.assertRegex(asm, r"mov g0,(r\d+)\nmov g1,g0\nmov \1,g1\nbx _other$")
        self.assertNotIn("callx", asm)

    def test_unsafe_tail(self):
        for text in (
            TAIL.replace("Ret %2", "Ret %1"),
            TAIL.replace("Ret %2", "%3:i32 = Add %2, 1\n  Ret %3"),
            TAIL.replace("MustTail @other", "Tail.other"),
            TAIL.replace("@other", "@undefined"),
            TAIL.replace("%2:i32", "%3:i32 = Call @setjmp %0\n  %2:i32"),
        ):
            with self.subTest(ir=text), self.assertRaises(ValueError):
                self.tail(text)
        self.assertEqual(
            Module().finish(["callx _setjmp", "ret"]), ["callx _setjmp", "ret"]
        )

    def test_no_arg_void_tail(self):
        body = "func f() -> void {\nb0:\n  MustTail @other\n  Ret\n}"
        asm = Module(jt=True).compile(
            body,
            "f",
            "",
            hashlib.sha256(body.encode()).hexdigest(),
            {"other": ("", None)},
            {},
        )
        self.assertTrue(asm.endswith("bx _other"))

    def test_recurrence(self):
        asm = compile_one(LOW, "low", "ii", True, jt=True)
        self.assertIn("mulo ", asm)
        self.assertNotIn("emul ", asm)
        with self.assertRaises(ValueError):
            compile_one(LOW, "low", "ii", True)

    def test_unsafe_narrowing(self):
        for body, abi in (
            (LOW.replace("  %8:i32", "  Store.i32 %4, %0\n  %8:i32"), "ii"),
            (
                LOW.replace("i32, i32", "i64, i32")
                .replace("%0:i32", "%0:i64")
                .replace("  %2:i64 = ZExt %0\n", "")
                .replace("b0: %2", "b0: %0"),
                "pi",
            ),
            (LOW.replace("  %8:i32 = Trunc %4", "  %8:i32 = Eq %4, 0"), "ii"),
        ):
            with self.subTest(ir=body), self.assertRaises(ValueError):
                compile_one(body, "low", abi, True, jt=True)

    def test_padding(self):
        text = """func clear(i64) -> void {
b0:
  %0:i64 = Arg #0
  %1:i64 = Syscall.volatile_write1 0, %0, 0
  Ret
}"""
        self.assertIn("stob ", compile_one(text, "clear", "p", True, jt_next=True))
        for bad in ("1, %0, 0", "0, %0, 1", "0, %0, %0"):
            with self.assertRaises(ValueError):
                compile_one(text.replace("0, %0, 0", bad), "clear", "p", True, jt=True)

    def test_external_ids(self):
        body = "func f() -> i32 {\nb0:\n  %1:i64 = GlobalAddr #7\n  Ret 0\n}"
        symbol = "global #7 shared\n"
        self.assertIn("GlobalAddr shared", definition(symbol + body, "f"))
        for text in (body, symbol + symbol + body):
            with self.assertRaises(ValueError):
                definition(text, "f")
