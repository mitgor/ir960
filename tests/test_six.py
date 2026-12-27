"""Small backend tests that run without Docker, Doom or the toolchain."""

import unittest
from itertools import product

from experiments.six import lower


class Six(unittest.TestCase):
    def test_exact_input_required(self):
        for name in (*lower.passes, "unknown"):
            with self.assertRaises(ValueError):
                lower.lower(name, b"unreviewed\n")

    def test_projection_preserves_wrapped_coordinates(self):
        # Exercise carries across the 16-bit fraction, 7-bit index and
        # 32-bit accumulator, including negative steps represented as words.
        edge = (0, 1, 0xFFFF, 0x10000, 0x7FFFFF, 0x800000, 0x80000000, 0xFFFFFFFF)
        for start, step in product(edge, repeat=2):
            scaled = (start << 9) & 0xFFFFFFFF
            for i in range(201):
                self.assertEqual(scaled >> 25, ((start + i * step) >> 16) & 127)
                scaled = (scaled + (step << 9)) & 0xFFFFFFFF

    def test_column_select_and_wrap(self):
        post = (
            "cmpibge g5,g0,H\nmov g5,r6\nb H_done\nH:\nmov g4,r6\nH_done:\n"
            "cmpibg 0,g5,L\nmov r6,g5\nb L_done\nL:\nmov 0,g5\nL_done:\n"
        )
        asm = (
            "ldconst 0x7f,r14\nLdoom_column_c_b1:\n"
            + "shri 16,r4,g4\nand r14,g4,g4\n" * 18
            + "Ldoom_column_c_b16:\n"
            + post * 18
        )
        result = lower.column(asm)
        self.assertIn("shlo 9,r4,r4\nshlo 9,g3,g3", result)
        self.assertEqual(result.count("shro 25,r4,g4"), 18)
        self.assertNotIn("and r14", result)
        self.assertEqual(
            result.count("cmpibl g5,g0,H\nmov g4,g5\nH:\ncmpible 0,g5,L\nmov 0,g5"), 18
        )

    def test_high_word_corrections(self):
        asm = "".join(
            f"shri 31,g{i},r14\nand g{1 - i},r14,r14\nsubo r14,r13,r13\n"
            for i in range(2)
        )
        result = lower.fixed(asm)
        for i in range(2):
            self.assertIn(
                f"bbc 31,g{i},LFixedMul_b0_sign{i}\nsubo g{1 - i},r13,r13\nLFixedMul_b0_sign{i}:",
                result,
            )
        self.assertNotIn("r14", result)
        with self.assertRaises(ValueError):
            lower.fixed(asm.replace("shri", "shro", 1))

    def test_wide_copy_alignment_and_limit(self):
        asm = (
            "ldconst 0xffffffe0,r9\nLdoom_screen_copy_b10:\nLdoom_screen_copy_b12:\nret"
        )
        result = lower.copy(asm)
        self.assertIn("ldconst 0xffffff80,r9", result)
        self.assertIn("and 15,g3,g3\ncmpobne 0,g3,Ldoom_screen_copy_b11", result)
        for op, width in (("l", 8), ("q", 16)):
            self.assertEqual(result.count(f"ld{op} "), 128 // width)
            self.assertEqual(result.count(f"st{op} "), 128 // width)
            self.assertIn(f"st{op} r12,{128 - width}(g0)", result)
            self.assertNotIn(f"st{op} r12,128(g0)", result)

    def test_fill_fallbacks(self):
        stores = "".join(f"stob g1,{i or ''}(g2)\n" for i in range(8))
        asm = "Ldoom_nl_memset_b4:\n" + stores + "Ldoom_nl_memset_b5:\nret"
        result = lower.fill(asm)
        self.assertTrue(result.endswith(asm))
        self.assertIn("cmpobg 16,g3,Ldoom_nl_memset_b4\n", result)
        self.assertIn("and 15,g2,g4\ncmpobe 0,g4,Ldoom_nl_memset_b4_aligned", result)
        self.assertEqual(result.count("stq r4,"), 5)
        with self.assertRaises(ValueError):
            lower.fill(asm.replace("stob g1", "stob g0"))

    def test_plane_bytes_and_clip_indices_use_current_column(self):
        asm = """ld _rw_x,g0
ld _rw_stopx,g1
cmpibge g0,g1,end
LR_RenderSegLoop_b1:
ld _ceilingplane,g3
stob g1,21(g3)[g0*1]
ld _ceilingplane,g0
ld _rw_x,g1
stob g2,343(g0)[g1*1]
ld _rw_x,g0
ldis _floorclip[g0*2],g1
ld _rw_x,g0
addo 1,g0,g0
st g0,_rw_x
ld _rw_stopx,g1
cmpibl g0,g1,loop
"""
        result = lower.walls(asm)
        self.assertEqual(result.count("ld _rw_x,"), 1)
        self.assertIn("stob g1,21(g3)[r8*1]\nstob g2,343(g3)[r8*1]", result)
        self.assertIn("ldis _floorclip[r8*2],g1", result)
        self.assertIn("addo 1,r8,r8\nst r8,_rw_x\ncmpibl r8,r3,loop", result)
        with self.assertRaises(ValueError):
            lower.walls("mov g1,r8\n" + asm)

    def test_span_clusters_keep_displacements_and_scalar_tail(self):
        asm = """Ldoom_span_b3:
stob g3,(g0)
stob r4,1(g0)
addo 2,g0,g0
Ldoom_span_b4:
Ldoom_span_b5:
addo g4,g3,g7
and 3,g0,r5
cmpobe 0,r5,Ldoom_span_b7
Ldoom_span_b6:
stob r4,3(g0)
b Ldoom_span_b8
Ldoom_span_b7:
st g3,(g0)
Ldoom_span_b8:
Ldoom_span_b9:
ret"""
        result = lower.spans(asm)
        self.assertEqual(result.count("and 3,g0,r5"), 1)
        self.assertIn("stob r4,7(g0)", result)
        self.assertIn("stob r4,15(g0)", result)
        self.assertIn("st g3,12(g0)", result)
        self.assertEqual(result.count("subo 8,g5,g5"), 3)
        self.assertEqual(result.count("subo 2,g5,g5"), 3)
        self.assertTrue(result.endswith("Ldoom_span_b9:\nret"))
