"""Small checks for the reviewed late passes without an i960 toolchain."""

import json
import tempfile
import unittest
from pathlib import Path

from experiments.cross import lower, record


class Cross(unittest.TestCase):
    def test_digest_and_attribution_coverage(self):
        pins = json.loads(Path(lower.__file__).with_name("reviewed.json").read_text())
        self.assertEqual(set(pins), set(lower.sources))
        self.assertCountEqual(record.names, pins.keys())
        self.assertEqual(len(record.groups), 6)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / next(iter(lower.sources.values()))).write_text("unreviewed")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_copy_alignment_and_short_tail(self):
        label = "Ldoom_nl_memcpy_b"
        result = lower.copy_loop(
            f"ldconst 0xffffffff,r14\n{label}4:\nbyte-loop\n{label}5:\n"
        )
        self.assertIn(f"cmpobg 4,g2,{label}5\nor g0,g1,g4", result)
        for width, suffix, fallback in ((16, "q", 2), (8, "l", 3), (4, "", 4)):
            self.assertIn(f"cmpobg {width},g2,", result)
            self.assertIn(
                f"and {width - 1},g4,g5\ncmpobne 0,g5,{label}{fallback}", result
            )
            self.assertIn(f"ld{suffix} (g1),r12\nst{suffix} r12,(g3)", result)
            self.assertIn(f"subo {width},g2,g2\ncmpoble {width},g2,", result)
        self.assertIn(f"{label}4:\nbyte-loop\n{label}5:\ncmpobe 0,g2,{label}7", result)

    def test_column_stack_job_and_labels(self):
        caller = (
            "lda 64(sp),sp\nLR_DrawColumnLow_b5:\n"
            + "".join(f"st g1,{64 + 4 * i}(fp)\n" for i in range(8))
            + "callx _doom_column_c\nret\nLR_DrawColumnLow_b6:\nret\n"
        )
        callee = (
            "ld 28(g0),g0\ncmpobne 0,g7,Ldoom_column_c_b6\nLdoom_column_c_b6:\nret\n"
        )
        result = lower.fuse_column(caller, callee)
        self.assertIn(
            "cmpobne 0,g7,LR_DrawColumnLow_b5_b6\nLR_DrawColumnLow_b5_b6:", result
        )
        self.assertIn("addo 1,r4,g5", result)
        self.assertTrue(result.endswith("LR_DrawColumnLow_b6:\nret\n"))
        for token in ("callx", "(fp)", "(sp)"):
            self.assertNotIn(token, result)
        with self.assertRaises(ValueError):
            lower.fuse_column(caller.replace("st g1,64(fp)\n", ""), callee)

    def test_inlining_uses_call_scratch_and_unique_labels(self):
        callee = """LFixedMul_b0:
emul g0,g1,r12
bbc 31,g0,LFixedMul_b0_sign0
subo g1,r13,r13
LFixedMul_b0_sign0:
shlo 16,r13,r13
shro 16,r12,r12
or r12,r13,g0
ret
"""
        call = "callx _FixedMul\n"
        swap = "mov g0,r15\nmov g1,g0\nmov r15,g1\n"
        body = lower.inline_mul("R_PointOnSide", swap + call * 2, callee)
        self.assertEqual(body.count("emul g0,g1,g2"), 2)
        self.assertEqual(body.count("or g2,g3,g0"), 2)
        for i in range(2):
            self.assertIn(f"LR_PointOnSide_b0_mul{i}_sign0:", body)
        for token in ("r12", "r13", "r15", "callx"):
            self.assertNotIn(token, body)
        shifts = lower.inline_mul(
            "AM_clipMline", (call + "shri 16,g0,g0\n") * 4, callee
        )
        self.assertEqual(shifts.count("shlo 16,g3,g0\nshri 16,g0,g0"), 4)
        self.assertNotIn("shro", shifts)
        with self.assertRaises(ValueError):
            lower.inline_mul("R_PointOnSide", call, callee)

    def test_span_mask_and_low_detail_tail(self):
        sample = "shro 26,g3,g3\nand r14,r4,r4\nor r4,g3,g3\n"
        result = lower.span_index(sample * 31)
        self.assertEqual(result, "shro 26,g3,g3\nmodify r14,r4,g3\n" * 31)
        with self.assertRaises(ValueError):
            lower.span_index(sample * 30)
        caller = "mov 1,g6\nbx _doom_span\nerror_data:\n"
        callee = """_doom_span:
ldconst 0xfc0,r14
Ldoom_span_b0:
cmpobne 0,g6,Ldoom_span_b4
Ldoom_span_b4:
and 3,g0,r5
Ldoom_span_b9:
stob g1,(g0)
cmpobne 0,g6,Ldoom_span_b11
b Ldoom_span_b12
Ldoom_span_b11:
stob g1,1(g0)
Ldoom_span_b12:
ret
"""
        body = lower.specialize_span(caller, callee)
        self.assertNotIn("g6", body)
        self.assertIn("cmpobg 2,g5,LR_DrawSpanLow_b5_b9", body)
        self.assertIn("and 3,g0,r5", body)
        self.assertIn("stob g1,1(g0)", body)
        self.assertTrue(body.endswith("ret\nerror_data:\n"))
        with self.assertRaises(ValueError):
            lower.specialize_span(caller.replace("mov 1", "mov 0"), callee)

    def test_automap_materializes_drawn_and_final_lines(self):
        label = "LAM_drawWalls_b"
        draw = f"lda _l.11,g0\ncallx _AM_drawMline\nb {label}23\n"
        coords = "ld (g0)[g1*1],g2\nst g2,_l.11\n"
        asm = (
            f"{label}1:\nshlo 6,r4,g1\n"
            + coords
            + f"ld _cheating,g2\ncmpobe 0,g2,{label}23\nbbs 5,g4,{label}18\n"
            + "".join(f"{label}{i}:\n" + draw for i in (6, 15, 16, 17, 18, 20, 21, 22))
            + f"{label}23:\nret\n"
        )
        result = lower.automap(asm)
        self.assertIn(f"cmpobe 0,r6,{label}23_skip", result)
        self.assertIn(f"bbs 5,g4,{label}22", result)
        self.assertEqual(result.count("callx _AM_drawMline"), 1)
        self.assertEqual(result.count("st g2,_l.11"), 2)
        self.assertIn(f"{label}23_draw:\nld (r4),g2", result)
        self.assertIn(
            f"{label}23_skip:\ncmpobne 1,r5,{label}23_next\nld (r4),g2", result
        )
        self.assertIn(f"subo 1,r5,r5\ncmpobne 0,r5,{label}2", result)
        with self.assertRaises(ValueError):
            lower.automap(asm.replace(draw, "", 1))

    def test_patch_post_cursor(self):
        result = lower.patch(
            "ldob 1(g4),g5\naddo 3,g4,g7\nsubo 1,g5,r5\n"
            "LV_DrawPatch_b19:\nret\nLV_DrawPatch_b18_taken:\nLV_DrawPatch_str42:\n.byte 0\n"
        )
        self.assertIn("addo 3,g4,g7\ncmpobe 0,g5,LV_DrawPatch_b18", result)
        self.assertEqual(result.count("ldob 1(g4),g5"), 1)
        self.assertIn("stob r5,2240(g6)", result)
        self.assertIn("LV_DrawPatch_b18:\naddo 1,g7,g4\nldob 1(g7),g5", result)
        self.assertTrue(result.endswith("ret\nLV_DrawPatch_str42:\n.byte 0\n"))
