"""Audit the separate-module lowering without depending on the game sources."""

import hashlib
import unittest

from ir960 import compile_one
from modules import Module, definition, merge_words


def lower(body, abi="", imports=None, digest=None):
    return Module().compile(
        body,
        "f",
        abi,
        digest or hashlib.sha256(body.encode()).hexdigest(),
        imports or {},
        {},
    )


class Modules(unittest.TestCase):
    def test_external_binding_is_part_of_review(self):
        ir = """global #1 counter
func f() -> i32 {
b0:
  %1:i64 = GlobalAddr #1
  %2:i32 = Load.si16 %1
  Ret %2
}
"""
        body = definition(ir, "f")
        self.assertIn("ldis _counter,", lower(body))
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            lower(
                definition(ir.replace("counter", "other"), "f"),
                digest=hashlib.sha256(body.encode()).hexdigest(),
            )
        with self.assertRaises(ValueError):
            compile_one(ir, "f", "", internal=True)

    def test_reject_wide_memory_or_mismatched_pointer(self):
        ir = """func f(i64) -> i32 {
b0:
  %0:i64 = Arg #0
  %1:i64 = Load.i64 %0
  %2:i32 = Trunc %1
  Ret %2
}"""
        with self.assertRaises(ValueError):
            lower(ir, "p")
        with self.assertRaises(ValueError):
            lower(ir.replace("Load.i64", "Load.i32"), "i")

    def test_void_callback_preserves_live_argument(self):
        body = """func f(i64, i32) -> i32 {
b0:
  %0:i64 = Arg #0
  %1:i32 = Arg #1
  Call @ir_indirect0 %0
  Ret %1
}"""
        asm = lower(body, "pi", {"ir_indirect0": ("i", None)})
        self.assertRegex(asm, r"mov g1,(r\d+)\nLf_b0:\ncallx \(g0\)\nmov \1,g0")
        with self.assertRaises(ValueError):
            lower(body, "pi", {"ir_indirect0": ("i", "i32")})

    def test_frame_stays_alive_across_call(self):
        body = """func f() -> void {
b0:
  %0:i64 = Alloca #32
  %1:i64 = Add %0, 8
  Store.i16 %1, 1
  Call @use %0
  Ret
}"""
        asm = lower(body, imports={"use": ("i", None)})
        self.assertIn("lda 64(sp),sp", asm)
        self.assertIn("stos r12,72(fp)", asm)
        self.assertIn("lda 64(fp),g0\ncallx _use\nret", asm)
        with self.assertRaises(ValueError):
            lower(body.replace("#32", "#4096"), imports={"use": ("i", None)})

    def test_loop_equivalence_uses_seeds_and_steps(self):
        body = """b1:
  %0:i32 = Phi [b0: 0], [b2: %2]
  %1:i32 = Phi [b0: 0], [b2: %3]
  %2:i32 = Add %0, 1
  %3:i32 = Add %1, 1
  Ret %3
"""
        merged = merge_words(body)
        self.assertEqual(merged.count("Phi"), 1)
        self.assertIn("Ret %2", merged)
        for other in (
            body.replace("Add %1, 1", "Add %1, 2"),
            body.replace("[b0: 0]", "[b0: 1]", 1),
            body.replace("b2: %3", "b3: %3"),
        ):
            self.assertEqual(merge_words(other), other)

    def test_indexed_word_load_and_indirect_tail(self):
        body = """func f(i32) -> void {
b0:
  %0:i32 = Arg #0
  %1:i64 = GlobalAddr hooks
  %2:i64 = ZExt %0
  %3:i64 = Shl %2, 2
  %4:i64 = Add %1, %3
  %5:i64 = Load.i32 %4
  Call @ir_indirect0 %5
  Ret
}"""
        asm = lower(body, "i", {"ir_indirect0": ("i", None)})
        self.assertIn("ld _hooks[g0*4],g0\nbx (g0)", asm)
