"""Small independent checks on the slim renderer's arithmetic and tables."""

import random
import tempfile
import unittest
from pathlib import Path

from experiments.slim import lower, wall

MASK = (1 << 32) - 1


class Slim(unittest.TestCase):
    def test_require_reviewed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "lean").mkdir()
            (root / lower.inputs["R_RenderSegLoop"]).write_text("different")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_lighting_pages_are_disjoint_from_counters(self):
        self.assertLess(wall.HOT, 1024)
        for page in range(wall.LIT):
            code = (64 + page) * 16
            self.assertLessEqual(code, 0xFFFF)
            self.assertGreater(code, wall.HOT)
            self.assertEqual(code * 16 - 16384, page * 256)
        self.assertEqual(wall.TEXELS * 32 * 2, 163840)

    def test_signed_projection(self):
        # The shifted high word supplies the fractional product with floor
        # rounding even when x or the trigonometric component is negative.
        rng = random.Random(960)
        edge = [-(1 << 31), -65537, -65536, -1, 0, 1, 65536, (1 << 31) - 1]
        for x in edge + [rng.randint(edge[0], edge[-1]) for _ in range(512)]:
            for q in (-65536, -65535, -1, 0, 1, 32767, 65535, 65536, 65537, 131071):
                shifted = (q << 16) & MASK
                high = ((x & MASK) * shifted) >> 32
                if x < 0:
                    high -= shifted
                high += (q >> 16) * x
                self.assertEqual(high & MASK, ((x * q) >> 16) & MASK)

    def test_column_dispatch(self):
        labels = (wall.P + "_post", wall.P + "_normal", "Llit")
        sample = "".join(f"{name}:\nand 15,g5,r9\n{name}_loop:\n" for name in labels)
        output = wall.dispatch(sample)
        for name in labels:
            rows = (
                output.split(name + "_sizes:\n")[1]
                .split(name + "_loop:\n")[0]
                .splitlines()
            )
            self.assertEqual(len(rows), 201)
            for count in range(1, 201):
                offset, entry, end, unused = (
                    rows[count].removeprefix(".long ").split(",")
                )
                first = int(entry.split("_")[-1])
                self.assertLess(first, 16)
                self.assertEqual(int(offset) + 320 * first, 0)
                self.assertEqual((int(end) - int(offset)) % (16 * 320), 0)
                self.assertEqual(int(end), count * 320)
                self.assertEqual(unused, "0")

    def test_repeated_texel_bound(self):
        for step in (1, 2047, 2048, 2049, 4096, 11264):
            for frac in (0, 1, 32767, 65534, 65535):
                rows = 1 + ((65535 & ~frac) // step)
                self.assertLess(frac + (rows - 1) * step, 65536)
                self.assertGreaterEqual(frac + rows * step, 65536)
                if step >= 2048:
                    self.assertLessEqual(rows, 32)
