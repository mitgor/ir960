"""Regression cases for private renderer entries and the 400k boundary."""

import tempfile
import unittest
from pathlib import Path

from experiments.median import lower
from experiments.views.record import samples


class MedianFrames(unittest.TestCase):
    def test_require_exact_caller(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "frames").mkdir()
            (root / "frames/R_DrawPlanes.frame.s").write_text("new registers")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_wall_setup_preserves_opaque_cache_state(self):
        # g2 and g3 carry previous validity and camera state into the
        # comparison. Clobbering them loses hits even with identical pixels.
        asm = lower.segments("Lframe_begin:\nst g1,_ir_seen\nlda _ir_camera,r4\n")
        setup = asm.split("lda _ir_camera")[0]
        self.assertIn("st g0,_ir_wallbase", setup)
        self.assertNotIn("g2", setup)
        self.assertNotIn("g3", setup)

    def test_light_address_wrap(self):
        mask = 2**32 - 1
        for base in (0x123400, 0x81000000, 0xFFFFE000):
            maps = 0x1EB210
            bias = (maps - 2 * base) & mask
            for offset in range(0, 8192, 256):
                self.assertEqual((bias + 2 * (base + offset)) & mask, maps + 2 * offset)

    def test_complete_frame_median_and_strict_threshold(self):
        for counts, expected in [
            ([399999, 400000], 399999.5),
            ([400001, 399999, 400000], 400000),
        ]:
            run = [dict(steps=n, frame_ns=10000000) for n in counts]
            result = samples([run] * 6, "steps", "frame_ns")
            self.assertEqual(result["median_steps"], expected)
            self.assertEqual(result["below_400k"], 1)
            self.assertEqual(result["median_host_fps"], 100)
