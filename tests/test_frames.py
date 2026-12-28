"""Boundaries for the complete-frame study, independent of the pinned SDK."""

from pathlib import Path
import tempfile
import unittest

from experiments.frames import lower, opaque


class CompleteFrames(unittest.TestCase):
    def test_require_reviewed_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "views").mkdir()
            (root / "views/R_DrawColumnLow.view.s").write_text("different allocation")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_bounded_post_never_wraps_at_128(self):
        for start in (0, 65535, (127 << 16) + 65535, 183 << 16):
            for step in (1, 4096, 5461, 5462, 11264):
                for n in (12, 13, 16, 31, 127, 200):
                    pos = start
                    actual = []
                    while len(actual) < n:
                        length = min(12, n - len(actual), 1 + ((~pos) & 65535) // step)
                        actual.extend([pos >> 16] * length)
                        pos += step * length
                    self.assertEqual(
                        actual, [(start + i * step) >> 16 for i in range(n)]
                    )

    def test_remainder_destinations(self):
        for group, stride, limit in ((16, 320, 200), (32, 2, 320)):
            for n in range(1, limit + 1):
                skip = (-n) & (group - 1)
                ptr = -skip * stride
                at = []
                for block in range((n + group - 1) // group):
                    self.assertNotEqual(ptr, n * stride)
                    at.extend(
                        ptr + stride * i for i in range(skip if not block else 0, group)
                    )
                    ptr += group * stride
                self.assertEqual(ptr, n * stride)
                self.assertEqual(at, list(range(0, n * stride, stride)))

    def test_plane_key_ranges(self):
        # Both intervals include the last column after rounding the start
        # down. No aligned word crosses over into the next snapshot slot.
        for offset, slot, end in ((21, 24, 188), (343, 188, 352)):
            for lo in range(160):
                for hi in range(lo, 160):
                    first = (lo + (offset % 4)) & ~3
                    last = (hi + (offset % 4)) & ~3
                    self.assertGreaterEqual(first, 0)
                    self.assertLessEqual(slot + last + 4, end)
                    self.assertLessEqual((offset & ~3) + first, offset + lo)
                    self.assertGreater((offset & ~3) + last + 4, offset + hi)

    def test_copy_groups(self):
        asm = lower.copy(
            "Ldoom_screen_copy_b10_quad:\nold\nLdoom_screen_copy_b11:\nslow\n"
        )
        self.assertIn("Ldoom_screen_copy_b11:\nslow", asm)
        self.assertEqual(40, asm.count("ldq "))
        self.assertEqual(40, asm.count("stq "))
        for n in (64000, 53760):
            self.assertEqual(0, n % 640)
            self.assertEqual(0, n % 16)

    def test_command_record(self):
        self.assertEqual(32, 4 * (2 + len(opaque.FIELDS)))
        self.assertEqual(len(set(opaque.CAMERA)), len(opaque.CAMERA))
        self.assertIn("levelstarttic", opaque.CAMERA)
        self.assertIn("skytexturemid", opaque.CAMERA)
        self.assertIn("fixedcolormap", opaque.CAMERA)
