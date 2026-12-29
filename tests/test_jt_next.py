"""Safety boundaries for the opt-in JT passes."""

import unittest
from pathlib import Path
from ir960 import compile_one
from experiments.jt.fixtures import BRANCH
from jt_next import strength, chains, forward, zeros, unroll, factor


class Next(unittest.TestCase):
    def test_scale(self):
        for op, scale in (("shlo 3", 8), ("mulo 16", 16)):
            self.assertEqual(
                strength([op + ",g0,g1", "addo g2,g1,g1"]), [f"lda (g2)[g0*{scale}],g1"]
            )
        for last in ("addo g1,g1,g1", "addo g2,g1,g0", "subo g2,g1,g1"):
            lines = ["shlo 2,g0,g1", last]
            self.assertEqual(strength(lines), lines)

    def test_loaded(self):
        self.assertEqual(
            forward(["st g2,(g0)", "ld (g0),g2", "st g2,(g0)", "ld (g0),g1"]),
            ["st g2,(g0)", "mov g2,g1"],
        )
        for barrier in [
            "st g4,(g1)",
            "stob g4,(g0)",
            "callx _foo",
            "Lafter:",
            "movl g2,g0",
            "addo 1,g0,g0",
            "mov 3,g2",
            "cmpobe 0,g1,Lend",
            "mov 1,g3",
        ]:
            code = ["ld (g0)[g3*4],g2", barrier, "ld (g0)[g3*4],g2"]
            self.assertEqual(forward(code), code)
        self.assertEqual(len(forward(["ld (g0),g0"] * 2)), 2)

    def test_profile(self):
        order = ["b0", "b1", "b2", "b3"]
        profile = {
            "b0": {"b2": 5, "b1": 0},
            "b1": {"b2": 20, "b3": 1},
            "b2": {"b1": 99, "b0": 1},
        }
        self.assertEqual(chains(order, profile), ["b0", "b2", "b1", "b3"])
        asm = compile_one(
            BRANCH, "choose", "i", jt_next=True, profile={"b0": {"b1": 1, "b2": 99}}
        )
        self.assertLess(asm.index("Lchoose_b2:"), asm.index("Lchoose_b1:"))

    def test_budget(self):
        self.assertEqual(factor(256, 4, 1, lines=9), 8)
        code = [
            "mov 8,r4",
            "Lcount:",
            "addo 1,g0,g0",
            "subo 1,r4,r4",
            "cmpobne 0,r4,Lcount",
        ]
        self.assertEqual(unroll(code).count(code[2]), 8)
        self.assertEqual(unroll(code, ["b Lcount"]), code)
        for op in ["addo 1,r4,g0", "callx _f", "b Lelse", "ldq (r8),r4"]:
            other = code.copy()
            other[2] = op
            self.assertEqual(unroll(other), other)

    def test_alignment(self):
        code = [
            line for i in range(8) for line in ("mov 0,r4", f"stob r4,{i or ''}(g0)")
        ]
        out = zeros(code, "r6", "zero")
        self.assertIn("and 3,g0,r6", out)
        self.assertIn("st r4,4(g0)", out)
        self.assertEqual([x for x in out if x.startswith("stob")], code[1::2])
        self.assertEqual(zeros(code, "g0", "zero"), code)
        self.assertEqual(zeros(code[:-2], "r6", "zero"), code[:-2])

    def test_volatile(self):
        ir = Path("tests/kernels.ir").read_text()
        for name, abi in [("copy_page", "pp"), ("checked_page", "ppi")]:
            old = compile_one(ir, name, abi, jt=True)
            new = compile_one(ir, name, abi, jt_next=True)
            for op in ("ld ", "st "):
                self.assertEqual(old.count("\n" + op), new.count("\n" + op))
