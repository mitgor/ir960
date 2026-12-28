"""Standalone JT regression cases, no frontend or board required."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from experiments.jt.fixtures import BRANCH, PACKED, SELECT
from ir960 import compile_one
from jt import (
    schedule,
    share_tests,
    schedule_transfers,
    costed_loops,
    stream_cost,
    saves,
    fill_threshold,
    prefer_select,
)
from jt_patterns import crc_setup, clear_words, bounded_match
from ports.rtems.gzip.jt_tuned import optimize
from modules import Module

ROOT = Path(__file__).resolve().parents[1]
KERNELS = (ROOT / "tests/kernels.ir").read_text()


class JT(unittest.TestCase):
    def test_late_schedule(self):
        store = "stob g4,12(g1)"
        load = "ldob (g2),g4"
        add = "addo 1,g2,g2"
        src = "\n".join((load, store, add))
        self.assertEqual(schedule_transfers(src), "\n".join((load, add, store)))
        for hazard in (
            "addo 1,g2,g1",
            "addo 1,g4,g2",
            "addo g4,g3,g3",
            "addo 1,g2,g4",
            "Ltarget:\n" + add,
            "callx _foo\n" + add,
        ):
            code = src.replace(add, hazard)
            self.assertEqual(schedule_transfers(code), code)

    def test_jt_template_guards(self):
        with self.assertRaises(ValueError):
            optimize("unreviewed")
        with self.assertRaises(ValueError):
            clear_words("Lzero", 9)
        with self.assertRaises(ValueError):
            bounded_match("Lmatch", "Lend", 1)
        with self.assertRaises(ValueError):
            crc_setup("Ltest_", 1 << 32)
        init, tables = crc_setup("Ltest_", 0x82F63B78)
        self.assertIn("lda Ltest_low", init)
        self.assertIn("Ltest_high:", tables)

    def test_jt_costs(self):
        self.assertEqual(stream_cost([0, 4], 8), (9, 3))
        self.assertEqual(stream_cost([4, 8], 32), (6, 4))
        self.assertEqual(fill_threshold(), 32)
        self.assertTrue(prefer_select())
        self.assertEqual(
            saves([("g0", "r4"), ("g1", "r5")], Module.save_args),
            ["mov g0,r4", "mov g1,r5"],
        )

    def test_fill_guards(self):
        base = ["Lloop:", "stob g1,(g2)"] + [f"stob g1,{i}(g2)" for i in range(1, 8)]
        base += ["addo 8,g2,g2", "subo 8,g3,g3", "cmpoble 8,g3,Lloop"]
        self.assertIn("st r4,28(g2)", costed_loops(base, ["r4", "r5"]))
        for free in ([], ["r4"], ["g1", "r4"], ["r4", "g3"]):
            self.assertEqual(costed_loops(base, free), base)
        for pos, change in (
            (4, "stob g1,4(g2)"),
            (5, "st g1,4(g2)"),
            (6, "Ljoin:"),
            (-1, "cmpibl 8,g3,Lloop"),
        ):
            test = base.copy()
            test[pos] = change
            self.assertEqual(costed_loops(test, ["r4", "r5"]), test)

    def test_zero_store_barriers(self):
        move = "mov 0,r12"
        store = "st r12,(g1)"
        self.assertEqual(
            costed_loops([move, store, move, store], []), [move, store, store]
        )
        for gap in ["Ljoin:", "ld (g1),r12", "callx _f", "addo 1,r12,r12"]:
            code = [move, store, gap, move, store]
            self.assertEqual(costed_loops(code, []), code)

    def test_packed(self):
        with self.assertRaises(ValueError):
            compile_one(PACKED, "packed", "pi")
        self.assertIn(
            "ldob (g0)[g1*1],g0", compile_one(PACKED, "packed", "pi", jt=True)
        )
        for bad in (
            PACKED.replace("And %2, 3", "And %2, 7"),
            PACKED.replace("Shr %10, %14", "Shr %10, %2"),
        ):
            with self.assertRaises(ValueError):
                compile_one(bad, "packed", "pi", jt=True)

    def test_narrowing_guards(self):
        for body in (
            PACKED.replace(
                "%10:i32 = Load.i32!t2 %9",
                "%18:i64 = Syscall.volatile_read4 0, %9\n  %10:i32 = Trunc %18",
            ),
            PACKED.replace("  Ret %17", "  %18:i32 = Add %10, %17\n  Ret %18"),
            PACKED.replace("  %12:i32", "  %18:i32 = Add %2, 1\n  %12:i32").replace(
                "And %2, 3", "And %18, 3"
            ),
        ):
            asm = compile_one(body, "packed", "pi", jt=True)
            self.assertIn("ld (", asm)
            self.assertNotIn("ldob", asm)

    def test_stream(self):
        asm = compile_one(KERNELS, "copy_page", "pp", jt=True)
        loop = asm.split("Lcopy_page_b2:")[1].split("Lcopy_page_b3:")[0]
        self.assertEqual(loop.count("*4]"), 4)
        self.assertNotIn("addo 8,", loop)
        # Keep the counter word-sized so a nonzero seed is legal without
        # relying on the validator's separate i64 induction proof.
        nonzero = """func __ftl_export.sum(i64) -> i32 {
b0:
  %0:i64 = Arg #0
  Br b1
b1:
  %1:i32 = Phi [b0: 1], [b1: %7]
  %2:i64 = ZExt %1
  %3:i64 = Add %0, %2
  %4:i32 = Load.i8 %3
  %5:i64 = Add %3, 1
  %6:i32 = Load.i8 %5
  %7:i32 = Add %1, 2
  %8:i32 = Ult %7, 9
  CondBr %8, b1, b2
b2:
  %9:i32 = Add %4, %6
  Ret %9
}
"""
        self.assertNotIn(
            "*1]", compile_one(nonzero.replace("b0: 1", "b0: 0"), "sum", "p", jt=True)
        )
        self.assertIn("*1]", compile_one(nonzero, "sum", "p", jt=True))

    def test_compare_and_select(self):
        for op, suffix in (("Slt", "l"), ("Uge", "ge"), ("Eq", "e")):
            src = SELECT.replace("Slt", op)
            self.assertIn(
                f"sel{suffix} g1,g0,", compile_one(src, "choose", "ii", jt=True)
            )
            boolean = src.replace("  %3:i32 = Select %2, %0, %1\n  Ret %3", "  Ret %2")
            self.assertIn(
                f"sel{suffix} 0,1,", compile_one(boolean, "choose", "ii", jt=True)
            )
        cmp = "cmpo g0,g1"
        self.assertEqual(share_tests([cmp, "sele 0,1,g2", cmp]), [cmp, "sele 0,1,g2"])
        for middle in ["sele 0,1,g1", "addo 1,g0,g0", "Ljoin:", "callx _foo"]:
            code = [cmp, middle, cmp]
            self.assertEqual(share_tests(code), code)

    def test_schedule(self):
        def fill(body):
            return schedule(body, lambda op, values: values, {"Load.i8"})

        update = ("%4", "Add", ["%3", "1"])
        for op in ("Load.i8", "Mul"):
            src = [("%1", op, ["%0"]), ("%2", "Xor", ["%1", "1"])]
            self.assertEqual(fill(src + [update]), [src[0], update, src[1]])
            for barrier in [
                (None, "Call.f", []),
                ("%3", "Xor", ["%2", "1"]),
                (None, "Store.i8", ["%3", "%2"]),
            ]:
                body = src + [barrier, update]
                self.assertEqual(fill(body.copy()), body)

    def test_profile(self):
        profile = {"b0": {"b1": 1, "b2": 5}}
        asm = compile_one(BRANCH, "choose", "i", jt=True, profile=profile)
        self.assertIn("bbc 2,g0,Lchoose_b1\nLchoose_b2:", asm)
        self.assertIn("mov 12,g0", asm)
        self.assertIn("mov 9,g0", asm)
        for bad in (
            {"b0": {"b2": 2}},
            {"b1": {}},
            {"b0": {"b1": -2, "b2": 3}},
            {"b0": {"b1": True, "b2": 0}},
        ):
            with self.assertRaises(ValueError):
                compile_one(BRANCH, "choose", "i", jt=True, profile=bad)

    def test_invalid_cli_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "counts.json"
            p.write_text(json.dumps({"other": {}}))
            proc = subprocess.run(
                [
                    sys.executable,
                    ROOT / "ir960.py",
                    "--jt",
                    "--profile",
                    p,
                    ROOT / "tests/kernels.ir",
                    "copy_page:pp",
                ],
                capture_output=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(proc.stdout)
            self.assertIn(b"invalid JT profile", proc.stderr)

    def test_module_masks(self):
        body = """func f(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i32 = And %0, 3
  %3:i32 = And %1, -4
  %4:i32 = Or %2, %3
  Ret %4
}"""

        def emit(jt):
            return Module(extended=True, jt=jt).compile(
                body, "f", "ii", hashlib.sha256(body.encode()).hexdigest(), {}, {}
            )

        self.assertIn("modify ", emit(False))
        self.assertNotIn("modify ", emit(True))

    def test_product_across_call(self):
        body = (
            SELECT.replace("Slt %0, %1", "Mul %0, %1")
            .replace("Select %2, %0, %1", "Call @f\n  %4:i32 = Add %2, %3")
            .replace("Ret %3", "Ret %4")
        )
        self.assertRegex(
            compile_one(body, "choose", "ii", imports={"f": ""}, jt=True),
            r"mulo g1,g0,r[4-9]\ncallx",
        )

    def test_pressure(self):
        loads = "".join(f"  %{i}:i32 = Load.i32 %0\n" for i in range(1, 26))
        sums = "".join(
            f"  %{i + 24}:i32 = Add %{1 if i == 2 else i + 23}, %{i}\n"
            for i in range(2, 26)
        )
        text = (
            "func __ftl_export.f(i64) -> i32 {\nb0:\n  %0:i64 = Arg #0\n"
            + loads
            + sums
            + "  Ret %49\n}\n"
        )
        self.assertIn("(fp)", compile_one(text, "f", "p", jt=True))
