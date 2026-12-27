"""Small IR fragments for the opt-in three-function study."""

import hashlib
import unittest

from modules import Module


def lower(body, abi="ii", compact=True, words=()):
    types = ["i64" if k == "p" else "i32" for k in abi]
    args = "".join(f"  %{i}:{ty} = Arg #{i}\n" for i, ty in enumerate(types))
    text = f"func f({', '.join(types)}) -> i32 {{\nb0:\n" + args + body + "}"
    digest = hashlib.sha256(text.encode()).hexdigest()
    imports = {"ir_error3": ("iiii", None), "touch": ("i", None)}
    return Module(compact=compact, distinct_words=words).compile(
        text, "f", abi, digest, imports, {}
    )


MASKS = """  %2:i32 = And %0, -65536
  %3:i32 = And %1, 65535
  %4:i32 = Or %2, %3
  Ret %4
"""

CHECK = """  %1:i64 = GlobalAddr x
  %2:i32 = Load.si32 %1
  %3:i32 = Slt %2, 0
  CondBr %3, b1, b2
b1:
  Call @ir_error3 0, %2, 0, 0
  Br b2
b2:
  %4:i64 = GlobalAddr x
  %5:i32 = Load.si32 %4
  Ret %5
"""


class Compact(unittest.TestCase):
    def test_complementary_fields(self):
        asm = lower(MASKS)
        self.assertIn("modify ", asm)
        self.assertNotIn("and ", asm)
        self.assertNotIn("modify ", lower(MASKS, compact=False))
        for mask in ("65534", "65536", "-1", "%0"):
            with self.subTest(mask=mask):
                self.assertNotIn("modify ", lower(MASKS.replace("65535", mask)))

    def test_live_masked_input(self):
        body = MASKS.replace("  Ret %4", "  %5:i32 = Add %2, %4\n  Ret %5")
        self.assertNotIn("modify ", lower(body))

    def test_aligned_saves(self):
        body = """  Call @touch 0
  %3:i32 = Add %0, %1
  %4:i32 = Add %3, %2
  Ret %4
"""
        self.assertIn("movt g0,r4", lower(body, "iii"))
        self.assertIn("movl g0,r4", lower(body.split("  %4")[0] + "  Ret %3\n"))
        self.assertEqual(
            Module.save_args([("g1", "r4"), ("g2", "r5")]), ["mov g1,r4", "mov g2,r5"]
        )

    def test_diamond_and_flag(self):
        body = """  %2:i32 = Slt %0, 0
  CondBr %2, b2, b1
b1:
  %3:i32 = Or %1, 2
  %4:i32 = Sgt %0, 17
  %5:i32 = Select %4, %3, %1
  Br b3
b2:
  %6:i32 = Or %1, 1
  Br b3
b3:
  %7:i32 = Phi [b1: %5], [b2: %6]
  Ret %7
"""
        asm = lower(body)
        self.assertLess(asm.index("Lf_b3:"), asm.index("Lf_b2:"))
        self.assertIn("cmpibge 17,g0,Lf_select5\nor 2,g1,g1", asm)

    def test_preload_constant_select(self):
        body = """  %2:i32 = Slt %0, %1
  %3:i32 = Select %2, 4, 0
  Ret %3
"""
        asm = lower(body)
        self.assertIn("mov 0,g2\ncmpibge g0,g1,Lf_select3\nmov 4,g2", asm)

    def test_returning_error_reloads_on_slow_edge(self):
        asm = lower(CHECK, "p", words=("_x",))
        self.assertIn("callx _ir_error3\nld _x,", asm)
        self.assertNotIn("ld _x,", asm.split("Lf_b2:")[1])
        self.assertIn("ld _x,", lower(CHECK, "p").split("Lf_b2:")[1])

    def test_store_aliases_and_calls(self):
        for barrier in ("Store.i32 %0, 13", "Store.i32 %1, 13", "Call @touch 1"):
            with self.subTest(barrier=barrier):
                body = CHECK.replace("b2:\n", f"b2:\n  {barrier}\n")
                asm = lower(body, "p", words=("_x",))
                self.assertIn("ld _x,", asm.split("Lf_b2:")[1])
        body = CHECK.replace(
            "b2:\n", "b2:\n  %6:i64 = GlobalAddr y\n  Store.i32 %6, 13\n"
        )
        asm = lower(body, "p", words=("_x", "_y"))
        self.assertNotIn("ld _x,", asm.split("Lf_b2:")[1])
