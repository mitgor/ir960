"""Reproduce the original seven exports without Docker or a cross-toolchain."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/kernels.ir"


class BackendTest(unittest.TestCase):
    def test_baseline_assembly(self):
        exports = [
            "frame_fnv:pi",
            "stage_frame:ppi",
            "column:pppiii",
            "ready_index:i",
            "ring_space:iii",
            "copy_page:pp",
            "checked_page:ppi",
        ]
        assembly = subprocess.check_output(
            [sys.executable, ROOT / "ir960.py", FIXTURE, *exports]
        )
        expected = json.loads((ROOT / "results.json").read_text())["sha256"]["ir960.s"]
        self.assertEqual(hashlib.sha256(assembly).hexdigest(), expected)

    def test_wrong_pointer_signature(self):
        proc = subprocess.run(
            [sys.executable, ROOT / "ir960.py", FIXTURE, "frame_fnv:ii"],
            capture_output=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"unsupported IR or ABI", proc.stderr)

    def test_outgoing_cycle(self):
        from ir960 import compile_one

        ir = """func __ftl_export.swap(i32, i32) -> i32 {
b0:
  %1:i32 = Arg #0
  %2:i32 = Arg #1
  %3:i32 = Call @pair %2, %1
  Ret %3
}
"""
        asm = compile_one(ir, "swap", "ii", imports={"pair": "ii"})
        self.assertIn("mov g0,r15\nmov g1,g0\nmov r15,g1\ncallx _pair", asm)

    def test_live_across_call(self):
        from ir960 import compile_one

        ir = """func __ftl_export.keep(i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Call @other
  %2:i32 = Add %0, %1
  Ret %2
}
"""
        asm = compile_one(ir, "keep", "i", imports={"other": ""})
        self.assertIn("mov g0,r4", asm)
        self.assertNotIn("(fp)", asm)
