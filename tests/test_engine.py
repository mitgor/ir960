"""The new wide patterns are intentionally narrower than general i64 support."""

import unittest

from ir960 import compile_one

PRODUCT = """func __ftl_export.f(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i64 = SExt %0
  %3:i64 = SExt %1
  %4:i64 = Mul %2, %3
  %5:i64 = Sar %4, 16
  %6:i32 = Trunc %5
  Ret %6
}
"""
COPY = """func __ftl_export.f(i64, i64) -> i64 {
b0:
  %0:i64 = Arg #0
  %1:i64 = Arg #1
  %2:i64 = Load.i64 %1
  %3:i64 = Add %0, 8
  Store.i64 %3, %2
  Ret %0
}
"""


class EngineTest(unittest.TestCase):
    def test_signed_product(self):
        for shift in (1, 16, 31):
            asm = compile_one(PRODUCT.replace(", 16", f", {shift}"), "f", "ii")
            self.assertIn("emul g0,g1,r12", asm)
            self.assertEqual(asm.count("subo r14,r13,r13"), 2)
            self.assertIn(f"shro {shift},r12,r12", asm)
            self.assertIn(f"shlo {32 - shift},r13,r13", asm)

    def test_other_products_fail(self):
        for ir in (
            PRODUCT.replace("SExt", "ZExt", 1),
            PRODUCT.replace("16", "32"),
            PRODUCT.replace("16", "0"),
            PRODUCT.replace("Sar", "Shr"),
            PRODUCT.replace("  Ret", "  %7:i32 = Trunc %4\n  Ret"),
            PRODUCT.replace("  Ret", "  %7:i32 = Trunc %5\n  Ret"),
            PRODUCT.replace("  %5:i64 = Sar %4, 16\n", "").replace(
                "Trunc %5", "Trunc %4"
            ),
        ):
            with self.subTest(ir=ir), self.assertRaises(ValueError):
                compile_one(ir, "f", "ii")

    def test_copy_and_return_argument(self):
        asm = compile_one(COPY, "f", "pp->p")
        self.assertIn("ldl (g1),r12", asm)
        self.assertIn("stl r12,8(g0)", asm)
        with self.assertRaises(ValueError):
            compile_one(COPY, "f", "pp")
        with self.assertRaises(ValueError):
            compile_one(COPY.replace("Ret %0", "Ret %3"), "f", "pp->p")

    def test_unpaired_or_shared_wide_value_fails(self):
        for ir in (
            COPY.replace("  Store.i64 %3, %2\n", ""),
            COPY.replace("  Store.i64", "  %4:i32 = Load.i8 %1\n  Store.i64"),
            COPY.replace("  Ret", "  Store.i64 %0, %2\n  Ret"),
            COPY.replace("  Ret", "  %4:i32 = Trunc %2\n  Ret"),
            COPY.replace("Store.i64 %3, %2", "Store.i64 %3, %1"),
        ):
            with self.subTest(ir=ir), self.assertRaises(ValueError):
                compile_one(ir, "f", "pp->p")

    def test_comparison_value(self):
        ir = """func __ftl_export.f(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i32 = Sge %0, %1
  Ret %2
}
"""
        self.assertIn("cmpi g0,g1\ntestge", compile_one(ir, "f", "ii"))
