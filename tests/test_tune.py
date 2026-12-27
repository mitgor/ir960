"""Small programs covering the opt-in module transformations."""

import hashlib
import unittest

from modules import Module


def lower(body, abi="iii", tune=True):
    params = ", ".join("i64" if k == "p" else "i32" for k in abi)
    args = "".join(
        f"  %{i}:{'i64' if k == 'p' else 'i32'} = Arg #{i}\n" for i, k in enumerate(abi)
    )
    text = f"func f({params}) -> i32 {{\nb0:\n" + args + body + "}"
    digest = hashlib.sha256(text.encode()).hexdigest()
    return Module(tune=tune).compile(text, "f", abi, digest, {"touch": ("i", None)}, {})


class Tuning(unittest.TestCase):
    def test_adjacent_conditional_updates(self):
        body = """  %3:i32 = Sge %2, 0
  %4:i32 = Add %0, 3
  %5:i32 = Sub %1, 2
  %6:i32 = Select %3, %4, %0
  %7:i32 = Select %3, %5, %1
  %8:i32 = Add %6, %7
  Ret %8
"""
        self.assertIn(
            "cmpibg 0,g2,Lf_select6\naddo 3,g0,g0\nsubo 2,g1,g1\nLf_select6:",
            lower(body),
        )
        self.assertEqual(lower(body, tune=False).count("cmpibg "), 2)
        different = body.replace(
            "  %7:i32 = Select %3", "  %9:i32 = Sge %2, 1\n  %7:i32 = Select %9"
        )
        self.assertEqual(lower(different).count("cmpibg "), 2)

    def test_guard_register_is_updated(self):
        body = """  %3:i32 = Sge %0, 0
  %4:i32 = Add %0, 3
  %5:i32 = Sub %1, 2
  %6:i32 = Select %3, %4, %0
  %9:i32 = Sge %6, 0
  %7:i32 = Select %9, %5, %1
  %8:i32 = Add %6, %7
  Ret %8
"""
        self.assertEqual(lower(body, "ii").count("cmpibg 0,g0,"), 2)

    def test_true_value_live_after_select(self):
        body = """  %3:i32 = Add %0, 1
  %4:i32 = Sge %1, 0
  %5:i32 = Select %4, %3, %0
  %6:i32 = Add %3, %5
  Ret %6
"""
        asm = lower(body)
        self.assertLess(asm.index("addo 1,"), asm.index("cmpib"))

    def test_sign_value(self):
        body = """  %1:i32 = Slt %0, 0
  %2:i32 = Select %1, -1, 1
  Ret %2
"""
        self.assertIn("shri 31,g0,g0\nor 1,g0,g0", lower(body, "i"))
        self.assertNotIn("shri 31,", lower(body.replace("Slt", "Sle"), "i"))

    def test_fold_displacement_before_index(self):
        body = """  %2:i64 = Add %0, 343
  %3:i64 = ZExt %1
  %4:i64 = Shl %3, 1
  %5:i64 = Add %2, %4
  %6:i32 = Load.si16 %5
  Ret %6
"""
        self.assertIn("ldis 343(g0)[g1*2]", lower(body, "pi"))
        self.assertNotIn("ldis 343(g0)", lower(body, "pi", tune=False))

    def test_load_forwarding_barriers(self):
        body = """  %2:i32 = Load.i32 %0
  Br b1
b1:
  %3:i32 = Load.i32 %0
  Ret %3
"""
        self.assertEqual(lower(body, "pp").count("ld ("), 1)
        for action in ("Store.i32 %1, 1", "Call @touch %1"):
            with self.subTest(action=action):
                updated = body.replace("  Br b1", f"  {action}\n  Br b1")
                self.assertEqual(lower(updated, "pp").count("ld ("), 2)

    def test_load_forwarding_respects_signedness(self):
        body = """  %1:i32 = Load.si16 %0
  %2:i32 = Load.i16 %0
  %3:i32 = Add %1, %2
  Ret %3
"""
        asm = lower(body, "p")
        self.assertIn("ldis (", asm)
        self.assertIn("ldos (", asm)

    def test_no_forwarding_through_join(self):
        body = """  %2:i32 = Load.i32 %0
  %3:i32 = Eq %1, 0
  CondBr %3, b1, b2
b1:
  Store.i32 %0, 1
  Br b2
b2:
  %4:i32 = Load.i32 %0
  Ret %4
"""
        self.assertEqual(lower(body, "pi").count("ld ("), 2)

    def test_update_block_precedes_loop_test(self):
        body = """  Br b1
b1:
  %1:i32 = Phi [b0: %0], [b2: %2]
  %3:i32 = Eq %1, 0
  CondBr %3, b3, b2
b2:
  %2:i32 = Sub %1, 1
  Br b1
b3:
  Ret %1
"""
        asm = lower(body, "i")
        self.assertIn("b Lf_b1\nLf_b2:", asm)
        self.assertIn("cmpobne 0,g0,Lf_b2\nLf_b3:", asm)
