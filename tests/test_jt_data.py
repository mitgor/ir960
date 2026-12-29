"""Guards for the late JT memory paths and private data placement."""

import shutil
import struct
import subprocess
import sys
import unittest

from jt_data import version
from tools.data_order import slide, solve


class MemoryLoops(unittest.TestCase):
    free = ["r4", "r5", "r6", "r7"]

    def copies(self):
        code = ["Lc:"]
        for off in ("", "8", "16", "24"):
            code.extend([f"ldl {off}(g1),r12", f"stl r12,{off}(g0)"])
        return code + [
            "lda 32(g0),g0",
            "lda 32(g1),g1",
            "addo r9,g2,g2",
            "cmpobne 0,g2,Lc",
        ]

    def pixels(self):
        code = ["Lp:"]
        for i in range(8):
            code.extend(
                ["ldob (g2),g3", f"stob g3,{2 * i}(g0)", f"stob g3,{2 * i}(g1)"]
            )
        return code + [
            "lda 16(g1),g1",
            "lda 16(g0),g0",
            "subo 8,g4,g4",
            "cmpoble 8,g4,Lp",
        ]

    def test_quad(self):
        src = self.copies()
        code = version(src, self.free)
        self.assertEqual(
            code[1:4], ["or g1,g0,r4", "and 15,r4,r4", "cmpobne 0,r4,Lc_scalar"]
        )
        self.assertEqual(
            code[5:9], ["ldq (g1),r4", "stq r4,(g0)", "ldq 16(g1),r4", "stq r4,16(g0)"]
        )
        self.assertIn("cmpobne 0,g2,Lc_packed", code)
        self.assertIn("cmpobne 0,g2,Lc_scalar", code)
        self.assertEqual(version(src, self.free[:-1]), src)
        for k, bad in [
            (2, "st r12,(g0)"),
            (5, "ldl 24(g1),r12"),
            (-4, "lda 16(g0),g0"),
            (-2, "addo r9,g0,g0"),
        ]:
            altered = src.copy()
            altered[k] = bad
            self.assertEqual(version(altered, self.free), altered)

    def test_paired_bytes(self):
        src = self.pixels()
        code = version(src, self.free)
        self.assertEqual(
            code[1:5],
            [
                "bbs 0,g0,Lp_scalar",
                "addo 1,g0,r4",
                "cmpobne r4,g1,Lp_scalar",
                "ldconst 257,r5",
            ],
        )
        self.assertEqual(code.count("mulo r5,g3,r4"), 8)
        self.assertIn("stos r4,14(g0)", code)
        self.assertIn("cmpoble 8,g4,Lp_scalar", code)
        self.assertEqual(version(src, ["r4"]), src)
        for k, bad in [
            (1, "ldos (g2),g3"),
            (2, "stob g3,1(g0)"),
            (3, "stob g2,0(g1)"),
            (3, "stob g3,2(g1)"),
            (4, "callx _f"),
            (4, "ldob (g2),g0"),
            (-3, "lda 15(g0),g0"),
            (-1, "cmpible 8,g4,Lp"),
        ]:
            altered = src.copy()
            altered[k] = bad
            self.assertEqual(version(altered, self.free), altered)


@unittest.skipUnless(
    shutil.which("c++") and sys.byteorder == "little",
    "needs a little-endian C++17 host",
)
class Placement(unittest.TestCase):
    rows = [(4096, 16, 16, "a"), (4112, 16, 16, "b")]

    @staticmethod
    def trace(*addresses):
        return b"".join(struct.pack("<II", a, 0x100000) for a in addresses)

    def test_slide(self):
        # The second line in the range aliases a fixed line at 16.
        trace = self.trace(16, 4112, 16, 0x80001010, 4112)
        report = slide(4096, 4128, trace)
        self.assertEqual(report["padding"], 16)
        self.assertEqual(report["original"], [4, 1])
        self.assertEqual(report["predicted"], [2, 0])
        for start, end in ((4, 32), (16, 16), (0, 1 << 30)):
            with self.assertRaises(ValueError):
                slide(start, end, trace)

    def test_relocation(self):
        # The first private line conflicts with fixed line zero.
        trace = self.trace(0, 4096) * 8
        report = solve(self.rows, trace, 32)
        self.assertEqual(report["original"], [16, 0, 32])
        self.assertEqual(report["predicted"], [2, 0, 32])
        self.assertEqual(report["order"], ["b", "a"])

    def test_word_validity_and_no_write_allocation(self):
        trace = self.trace(0x80000000, 0x80000000, 0, 1, 0x80000004, 4, 5)
        report = solve(self.rows, trace, 0)
        self.assertEqual(report["original"], [2, 2, 32])
        self.assertEqual(report["order"], ["a", "b"])

    def test_reject_invalid(self):
        for rows, trace in [
            (self.rows, b""),
            (self.rows, b"x"),
            (self.rows * 2, self.trace(0)),
            ([self.rows[0], (4100, 4, 4, "c")], self.trace(0)),
        ]:
            with self.assertRaises(ValueError):
                solve(rows, trace)
        with self.assertRaises(subprocess.CalledProcessError):
            solve([self.rows[0], (4128, 16, 16, "c")], self.trace(4112))
