"""Regression cases for the opt-in second batch of engine modules."""

import hashlib
import unittest

from experiments.next.lower import plane_offsets
from ir960 import compile_one
from modules import Module


def lower(body, abi="ii", extended=True):
    types = ["i64" if k == "p" else "i32" for k in abi]
    args = "".join(f"  %{i}:{t} = Arg #{i}\n" for i, t in enumerate(types))
    text = f"func f({', '.join(types)}) -> i32 {{\nb0:\n" + args + body + "}"
    digest = hashlib.sha256(text.encode()).hexdigest()
    return Module(extended=extended).compile(
        text, "f", abi, digest, {"ir_indirect1": ("ii", None)}, {}
    )


class Next(unittest.TestCase):
    def test_signed_displacements(self):
        body = """  %1:i64 = Add %0, -12
  %2:i32 = Load.i32 %1
  Ret %2
"""
        self.assertIn("ld -12(g0)", lower(body, "p"))
        self.assertNotIn("ld -12(g0)", lower(body, "p", False))
        self.assertIn(
            "ld _field-12,",
            lower(
                body.replace(
                    "%1:i64 = Add %0", "%3:i64 = GlobalAddr field\n  %1:i64 = Add %3"
                ),
                "p",
            ),
        )

    def test_fold_negative_offset_into_index(self):
        body = """  %2:i64 = Add %0, 343
  %3:i64 = SExt %1
  %4:i64 = Add %2, %3
  %5:i64 = Add %4, -1
  %6:i32 = Load.i8 %5
  Ret %6
"""
        self.assertIn("ldob 342(g0)[g1*1]", lower(body, "pi"))

    def test_large_add(self):
        body = """  %1:i32 = Add %0, 3221225472
  Ret %1
"""
        self.assertIn("lda -1073741824(g0),g0", lower(body, "i"))

    def test_path_local_literal(self):
        body = """  %1:i32 = Eq %0, 0
  CondBr %1, b1, b2
b1:
  Ret 420
b2:
  Ret %0
"""
        asm = lower(body, "i")
        self.assertLess(asm.index("Lf_b1:"), asm.index("ldconst 0x1a4,"))

    def test_callback_preserves_target(self):
        body = """  Call @ir_indirect1 %0, %1
  Ret 1
"""
        asm = lower(body, "pp")
        self.assertIn("mov g0,r13\nmov g1,g0\ncallx (r13)", asm)

    def test_shift_scope(self):
        body = """  %2:i32 = Sar %0, %1
  Ret %2
"""
        self.assertIn("shri g1,g0,", lower(body))
        for value in ("32", "-1"):
            with self.assertRaises(ValueError):
                lower(body.replace("Sar %0, %1", "Sar %0, " + value))
        text = (
            "func f(i32, i32) -> i32 {\nb0:\n  %0:i32 = Arg #0\n  %1:i32 = Arg #1\n"
            + body
            + "}"
        )
        with self.assertRaises(ValueError):
            compile_one(text, "f", "ii", internal=True)

    def test_plane_differences(self):
        body = """  %319:i64 = Sar %3, 4
  %5:i64 = Mul %319, -6148914691236517205
  %322:i64 = Sar %22, 3
  %24:i64 = Mul %322, -6667497857967307813
  %42:i64 = Sar %41, 1
"""
        fixed = plane_offsets(body)
        self.assertIn("%5:i32 = SDiv %3, 48", fixed)
        self.assertIn("%24:i32 = SDiv %22, 664", fixed)
        self.assertIn("%42:i32 = Sar %41, 1", fixed)
        with self.assertRaises(ValueError):
            plane_offsets(body.replace("Sar %22, 3", "Sar %22, 4"))
