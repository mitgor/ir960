"""Regression checks for the reviewed renderer schedules and timing boundaries."""

import tempfile
import unittest
from itertools import product
from pathlib import Path

from experiments.views import lower, profile, record


class Renderer(unittest.TestCase):
    def test_require_exact_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "R_MakeSpans.ir.s").write_text("different register allocation")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_require_all_octants(self):
        with self.assertRaises(ValueError):
            lower.angles("callx _SlopeDiv\n" * 7)
        asm = lower.angles(
            ("callx _SlopeDiv\nmov g0,r12\nmov g1,g0\nmov r12,g1\ncallx _SlopeDiv\n")
            * 4
        )
        self.assertNotIn("callx", asm)
        self.assertEqual(4, asm.count("shro 8,g0,g2"))
        self.assertEqual(4, asm.count("shro 8,g1,g2"))
        self.assertEqual(
            16, len(set(line for line in asm.splitlines() if line.endswith(":")))
        )

    def test_positive_step_post_bound(self):
        # The first sample is implied by the last sample only under all
        # three existing guards on row count, start and unsigned step.
        self.assertLess(0x7FFFFFFF + 199 * 0x7FFFFF, 1 << 32)
        for start, step, n, length in product(
            (0, 65535, 65536, 0x7FFFFFFF),
            (0, 1, 0x10000, 0x7FFFFF),
            (1, 8, 199, 200),
            (1, 127, 255),
        ):
            last = start + (n - 1) * step
            if last >> 16 < length:
                self.assertTrue(
                    all((start + i * step) >> 16 < length for i in range(n))
                )

    def test_end_pointer_matches_every_tail(self):
        for height in range(1, 201):
            skip = (-height) & 7
            ptr = -320 * skip
            stores = []
            for block in range((height + 7) // 8):
                self.assertNotEqual(ptr, height * 320)
                stores.extend(ptr + 320 * i for i in range(skip if not block else 0, 8))
                ptr += 2560
            self.assertEqual(ptr, height * 320)
            self.assertEqual(stores, list(range(0, ptr, 320)))


class Timing(unittest.TestCase):
    @staticmethod
    def trial():
        frames = [
            {"frame": 1},  # warm-up
            dict(
                frame=2,
                render_steps=300,
                steps=450,
                render_ns=10_000_000,
                frame_ns=15_000_000,
            ),
            dict(frame=3, render_steps=0, steps=60, render_ns=0, frame_ns=17_000_000),
            dict(
                frame=4,
                render_steps=600,
                steps=700,
                render_ns=30_000_000,
                frame_ns=35_000_000,
            ),
        ]
        phases = {name: dict(steps=100, imiss=0, miss=0) for name in record.phases}
        return dict(per_frame=frames, warm=1, phases_per_frame=phases)

    def test_exclude_automap_and_warmup(self):
        first, second = self.trial(), self.trial()
        second["per_frame"][1]["render_ns"] = 12_000_000
        numbers, result = record.measure([first, second])
        self.assertEqual(numbers, [2, 4])
        self.assertEqual(result["renderer"]["steps_per_frame"], 450)
        self.assertEqual(result["renderer"]["host_fps"], [50, 2e9 / 42_000_000])
        self.assertEqual(result["complete_3d"]["host_fps"], [40, 40])
        self.assertEqual(result["complete_3d"]["steps_per_frame"], 575)

    def test_reject_inconsistent_intervals(self):
        for field, value in [
            ("render_steps", 301),
            ("render_ns", 16_000_000),
            ("render_ns", 0),
        ]:
            other = self.trial()
            other["per_frame"][1][field] = value
            with self.assertRaises(AssertionError):
                record.measure([self.trial(), other])

    def test_reject_unknown_profiler(self):
        with self.assertRaises(ValueError):
            profile.instrument("def w_view(c): pass")
