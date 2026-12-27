"""Reproduce the original seven exports without Docker or a cross-toolchain."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/kernels.ir"


class BackendTest(unittest.TestCase):
    def test_baseline_assembly(self):
        exports = [
            "frame_fnv:pi", "stage_frame:ppi", "column:pppiii", "ready_index:i",
            "ring_space:iii", "copy_page:pp", "checked_page:ppi",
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
