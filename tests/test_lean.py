"""Check the layout and dispatch invariants used by the private kernels."""

import tempfile
import unittest
from pathlib import Path

from experiments.lean import lower, plane, wall


class Lean(unittest.TestCase):
    def test_require_reviewed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "fast").mkdir()
            (root / lower.inputs[0]).write_text("unreviewed")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_width_entries_cover_exactly_the_visible_span(self):
        code = plane.project("Lrow_b8:\nshri 20,r7,g0\nbx _ir_shaded_span\n")
        rows = code.split("Lwidth:\n")[1].split("Lray_miss:")[0].splitlines()
        self.assertEqual(len(rows), 161)
        for width in range(1, 161):
            bias, address, mask, end = rows[width].removeprefix(".long ").split(",")
            start = int(address.split("+")[1])
            self.assertEqual(start % 20, 0)
            self.assertEqual(int(mask), 0xFC00)
            self.assertEqual(int(end), 2 * width)
            stores = []
            base = int(bias)
            while base < int(end):
                stores.extend(base + 2 * i for i in range(start // 20, 32))
                base += 64
                start = 0
            self.assertEqual(stores, list(range(0, 2 * width, 2)))

    def test_wall_lighting_index(self):
        # The same palette need not be aligned to a page boundary.
        for base in (0x220000, 0x231C80, 0x8170FC):
            for slot in (0, 1, wall.TEXELS - 1):
                table = slot * 128 - 4 * (base >> 8)
                for light in range(32):
                    index = table + 4 * ((base + light * 256) >> 8)
                    self.assertEqual(index, 4 * (32 * slot + light))
                    self.assertLess(index, wall.TEXELS * 128)

    def test_dense_tiles(self):
        asm = plane.planes("shlo 6,g5,r5\nlda 1024(r5),r5\nlda 960(r5),r5\n")
        self.assertEqual(asm, "shlo 12,g5,r5\nlda 64(r5),r5\n")
