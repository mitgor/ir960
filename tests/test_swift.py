"""Independent checks for the profile and generated drawing tables."""

import json
import random
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from experiments.swift import fill, lower, planes, train, wall


class Swift(unittest.TestCase):
    def test_require_reviewed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "slim").mkdir()
            (root / "slim/R_DrawColumnLow.slim.s").write_text("unreviewed")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_training_filter(self):
        heat = Counter()
        widths = {}
        for height, step in [
            (0, 11265),
            (169, 11265),
            (100, 11264),
            (168, 11265),
            (7, 65536),
        ]:
            train.observe(heat, widths, 17, 3, 2, 31, height, step)
        self.assertEqual(heat, {(17, 2, 31): 189})
        self.assertEqual(train.hints(heat, widths), {"17": [0, 0, 1 << 31, 0]})

    def test_light_rotation(self):
        masks = json.loads(Path("experiments/swift/lights.json").read_text())
        self.assertEqual(
            sum(m.bit_count() for row in masks.values() for m in row), 2700
        )
        self.assertLessEqual((wall.LIT + 64) * 16, 65536)
        for mask in {v for row in masks.values() for v in row}:
            for bias in (0, 1, 7, 16, 31):
                rotated = ((mask << bias) | (mask >> (32 - bias))) & 0xFFFFFFFF
                for level in range(32):
                    self.assertEqual(
                        (rotated >> ((level + bias) % 32)) & 1, (mask >> level) & 1
                    )

    def test_aligned_stores(self):
        sizes = {"stq": 16, "stl": 8, "st": 4, "stos": 2, "stob": 1}
        for offset, n in [(5, 320), (13, 320), (0, 800)]:
            pos = 0
            for op, address in re.findall(
                r"^(st\w*) r4,(\d+)\(g0\)", fill.stores(offset, n), re.M
            ):
                self.assertEqual(int(address), pos)
                self.assertEqual((offset + pos) % sizes[op], 0)
                pos += sizes[op]
            self.assertEqual(pos, n)

    def test_end_relative_strip(self):
        table = planes.strip("Lwidth:\nLray_miss:\n").splitlines()[1:-1]
        code = planes.strip_code("Lshaded_bulk:\n").splitlines()
        self.assertEqual(len(table), 161)
        for k in range(1, 161):
            entry = int(table[k].split("+")[1].split(",")[0])
            self.assertEqual(entry % 20, 0)
            stores = [
                int(y)
                for line in code[entry // 4 :]
                for y in re.findall(r"stos r5,(\d+)\(g0\)", line)
            ]
            self.assertEqual(
                [offset - 320 + 2 * k for offset in stores], list(range(0, 2 * k, 2))
            )

    def test_vertical_guard(self):
        rng = random.Random(960)
        for _ in range(1024):
            start = rng.getrandbits(32)
            step = rng.randrange(65535)
            count = rng.randint(1, 160)
            end = (start + step * count) & 0xFFFFFFFF
            if (start ^ end) >> 26:
                continue
            for i in range(count):
                v = (start + i * step) & 0xFFFFFFFF
                self.assertEqual(v >> 26, start >> 26)

    def test_masked_post_bounds(self):
        code = wall.posts("mov r12,g3\nmov r13,g2\nLmask_next:\n")
        for n in range(1, 17):
            body = code.split(f"Lpost_pixels_{n - 1}:\n")[1]
            offsets = [int(k) for k in re.findall(r"stos g7,(-?\d+)\(g6\)", body)]
            self.assertEqual(
                [k + 320 * (n - 1) for k in offsets], [320 * i for i in range(n)]
            )
