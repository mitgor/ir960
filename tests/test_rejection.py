"""Adversarial IR and C-derived cases must fail before stdout is touched."""

import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
GOOD = "func __ftl_export.good() -> i32 {\nb0:\n  Ret 7\n}\n"


class Rejection(unittest.TestCase):
    def reject(self, ir, export, reason):
        with TemporaryDirectory() as work:
            path = Path(work) / "test.ir"
            path.write_text(GOOD + ir)
            p = subprocess.run(
                [sys.executable, ROOT / "ir960.py", path, "good:", export],
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(p.stdout, "")
            self.assertIn(reason, p.stderr)
            self.assertIn(export, p.stderr)
            self.assertNotIn("Traceback", p.stderr)

    def test_from_c(self):
        ir = (ROOT / "tests/reject.ir").read_text()
        self.reject(ir, "atomic_read:p", "b0: %3:i64 = Syscall")
        self.reject(ir, "upper:i", "b0: %4:i64 = Mul")

    def test_bad_inputs(self):
        for body, reason in [
            ("  %0:i32 = Call @other 1\n  Ret %0", "Call @other"),
            ("  Br b1\nb1:\n  %0:i32 = Phi [b1: 0]\n  Ret %0", "Phi"),
            ("  %0:i32 = Add %1, 1\n  Ret %0", "Add"),
            ("  %0:i32 = Shr 2, 32\n  Ret %0", "Shr"),
            ("  %0:i64 = Syscall.read4 0, 0\n  Ret 0", "Syscall.read4"),
            (
                "  %0:i64 = Add 2147483647, 1\n  %1:i32 = Slt %0, 0\n  CondBr %1, b1, b2\nb1:\n  Ret 1\nb2:\n  Ret 0",
                "unproved i64",
            ),
            ("  Br b9", "unknown successor"),
        ]:
            with self.subTest(reason=reason):
                self.reject(
                    "func __ftl_export.bad() -> i32 {\nb0:\n" + body + "\n}\n",
                    "bad:",
                    reason,
                )

    def test_limits(self):
        self.reject("", "bad:iiiiiiiii", "unsupported IR")
        self.reject("", "good:", "duplicate export")
        # No representation for a spill slot outside the supported frame.
        body = "".join(f"  %{i}:i32 = Xor 1, {i + 32}\n" for i in range(1010))
        self.reject(
            "func __ftl_export.bad() -> i32 {\nb0:\n" + body + "  Ret %1\n}\n",
            "bad:",
            "spill frame",
        )
