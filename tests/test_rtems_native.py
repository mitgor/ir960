"""Host regressions for the freestanding compiler and kernel review gates."""

import ctypes as c
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from i960fast import CPU
from ports.rtems.ten.loops import specialize
from ports.rtems.ten.lower import lower
from ports.rtems.ten.prepare import units

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "ports/rtems"
RING = re.search(
    r"^func __ftl_export\.ring_space.*?^}\n",
    (ROOT / "tests/kernels.ir").read_text(),
    re.M | re.S,
)[0]


class KernelRun(unittest.TestCase):
    def test_review_gates(self):
        with self.assertRaisesRegex(ValueError, "unreviewed IR"):
            lower("new", "function", "", "old")
        with self.assertRaisesRegex(ValueError, "unreviewed loop"):
            specialize("_Thread_Handler_initialization", "unexpected assembly")

    def test_totals(self):
        numbers = json.loads((PORT / "ten/results.json").read_text())
        names = {name for group in units.values() for name in group}
        self.assertEqual(len(names), 10)
        self.assertEqual(set(numbers.pop("checks")), names)
        for build in numbers.values():
            self.assertEqual(set(build["functions"]), names)
            for key in ("bytes", "instructions"):
                self.assertEqual(
                    build["selected_" + key],
                    sum(r[key] for r in build["functions"].values()),
                )


@unittest.skipUnless(shutil.which("cc"), "requires a host C compiler")
class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "native.so"
        subprocess.run(
            [
                "cc",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                "native.c",
                "encode.c",
                "-o",
                str(lib),
            ],
            cwd=PORT / "native",
            check=True,
        )
        cls.compile = c.CDLL(str(lib)).ir960_compile
        cls.compile.argtypes = [c.c_char_p, c.POINTER(c.c_uint), c.c_uint, c.c_void_p]
        cls.compile.restype = c.c_uint

    def emit(self, text, capacity=1024):
        out = (c.c_uint * (capacity + 1))()
        out[capacity] = 0x12345678
        n = self.compile(text.encode(), out, capacity, None)
        self.assertEqual(out[capacity], 0x12345678)
        self.assertLessEqual(n, capacity)
        return b"".join(x.to_bytes(4, "little") for x in out[:n])

    def test_reject(self):
        for text in (
            "",
            RING[:-2],
            RING + RING,
            RING.replace("Sub", "Bad"),
            RING.replace("%7", "%160"),
            RING.replace("#1", "#8"),
            RING.replace("Ret %7", "Ret %8"),
            RING.replace("Ret %7", "Br b15"),
            RING.replace("-1", "4294967296"),
        ):
            self.assertFalse(self.emit(text))
        for capacity in range(len(self.emit(RING)) // 4):
            self.assertFalse(self.emit(RING, capacity))

    def test_parallel_copy(self):
        # Swap two phi destinations simultaneously, then return their difference.
        text = """func __ftl_export.swap(i32, i32) -> i32 {
b0:
  %1:i32 = Arg #0
  %2:i32 = Arg #1
  Br b1
b1:
  %3:i32 = Phi [b0: %1], [b1: %4]
  %4:i32 = Phi [b0: %2], [b1: %3]
  %5:i32 = Phi [b0: 1], [b1: 0]
  CondBr %5, b1, b2
b2:
  %6:i32 = Sub %3, %4
  Ret %6
}
"""
        code = self.emit(text)
        cpu = CPU(0x10000, 0x1000, 0x1000)
        cpu.mem[0x1000 : 0x1000 + len(code)] = code
        cpu.r[31], cpu.r[1] = 0x2000, 0x2040
        cpu.r[16:18] = [7, 23]
        cpu.run(0x1000, 200)
        self.assertEqual(cpu.r[16], 16)
        self.assertEqual(cpu.r[1], 0x2040)
