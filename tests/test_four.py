"""Small synthetic checks for the reviewed renderer transformations."""

import unittest
from unittest.mock import patch

from experiments.four import lower


class Four(unittest.TestCase):
    def test_digest_required(self):
        for name in (*lower.targets, "other"):
            with self.assertRaises(ValueError):
                lower.lower(name, "func other() -> void {}")

    def test_changed_schedule_rejected(self):
        body = "b7:\nb50:\n"
        pins = patch.dict(lower.reviewed["ir"], R_StoreWallRange=lower.digest(body))
        fake = patch.object(lower.Module, "compile", return_value="changed")
        with pins, fake, patch.object(lower, "wall", return_value=body):
            with self.assertRaises(ValueError):
                lower.lower("R_StoreWallRange", body)

    def test_checked_load_region(self):
        body = """b0:
  %1:i32 = Load.si32!t2 %0
b1:
  %2:i32 = Load.si32!t2 %0
  %3:i32 = Load.si32!t2 %4
  %5:i64 = Load.si32!t2 %0
b2:
  %6:i32 = Load.si32!t2 %0
"""
        self.assertEqual(
            lower.reuse_fields(body, "b1:", "b2:", {"%0"}),
            body.replace("%5:i64 = Load.si32!t2 %0", "%5:i64 = Copy %2"),
        )
        with self.assertRaises(ValueError):
            lower.reuse_fields(
                body.replace("i64 = Load.si32", "i64 = Load.i32"), "b1:", "b2:", {"%0"}
            )
        with self.assertRaises(ValueError):
            lower.reuse_fields(body, "b1:", "b2:", {"%9"})

    def test_origin_guard(self):
        body = """b0:
  %9:i32 = Eq %4, 0
  CondBr %9, b9, b1
b1:
  CondBr %17, b10, b2
b9:  ; preds b0
  %12:i32 = Eq %7, 0
  CondBr %12, b17, b10
b10:  ; preds b1 b9
  CondBr %20, b14, b11
b14:  ; preds b10
  %22:i32 = Sgt %4, %7
  CondBr %22, b16, b15
b15:  ; preds b14
"""
        after = lower.sink_zero_test(body)
        self.assertTrue(after.startswith("b0:\n  Br b1\n"))
        self.assertIn("CondBr %22, b16, b9\nb9:", after)
        self.assertIn("CondBr %12, b17, b15\nb15:", after)
        self.assertEqual(after.count(" = Eq "), 1)

    def test_literal_lifetime(self):
        asm = (
            "LR_StoreWallRange_b0:\n"
            + "mov 0,r12\nst r12,_a\nmov 1,r12\nst r12,_b\n" * 3
        )
        result = lower.store_literals(asm)
        self.assertTrue(result.startswith("mov 0,r3\nmov 1,r13\n"))
        self.assertEqual(result.count("st r3,_a"), 3)
        self.assertEqual(result.count("st r13,_b"), 3)
        for live in ("mov g0,r3", "callx (r13)", "emul g0,g1,r12", "ldl (g0),r12"):
            with self.assertRaises(ValueError):
                lower.store_literals(asm + live + "\n")

    def test_span_unroll(self):
        loop = """LR_DrawPlanes_b12:
ldob 20(r6)[r5*1],g1
ldob 342(r6)[r5*1],g2
ldob 21(r6)[r5*1],g3
ldob 343(r6)[r5*1],g4
mov r5,g0
callx _R_MakeSpans
addo 1,r5,r5
cmpible r5,r7,LR_DrawPlanes_b12
LR_DrawPlanes_b13:
ret"""
        asm = lower.unroll_spans(loop)
        self.assertTrue(asm.endswith(loop))
        self.assertIn("subo 3,r7,r12", asm)
        self.assertIn("ldob 346(r6)[r5*1],g4\naddo 3,r5,g0", asm)
        self.assertEqual(asm.count("callx "), 5)
        for broken in (
            "mov 1,r12\n" + loop,
            loop.replace("20(r6)[r5", "20(r6)[r8"),
            loop.replace("cmpible", "cmpibl"),
        ):
            with self.assertRaises(ValueError):
                lower.unroll_spans(broken)
