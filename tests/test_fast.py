"""The sparse layout and packed projection are independent of the SDK."""

import tempfile
import unittest
from pathlib import Path
from experiments.fast import flats, lower


class FlatBank(unittest.TestCase):
    def test_require_reviewed_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "median").mkdir()
            (root / "median/R_DrawPlanes.median.s").write_text("different layout")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_interleaved_pages_are_disjoint(self):
        # One lane per flat. Every 1024-element row covers sixteen 64-wide lanes.
        for pages in (flats.LIMIT, flats.PAGES):
            addresses = set()
            for page in range(pages):
                base = (page // 16) * 65536 + (page % 16) * 64
                for y in range(64):
                    start = base + 1024 * y
                    self.assertNotIn(start, addresses)
                    self.assertEqual(start % 64, 0)
                    addresses.add(start)
            self.assertEqual(max(addresses) + 64, pages * 4096)
            self.assertEqual(len(addresses), pages * 64)

    def test_sparse_index_preserves_packed_carry(self):
        # Unsigned accumulation carries out of the low half into the high half.
        # Compare all texel coordinates with both edges of the fractional bits.
        for x in range(64):
            for y in range(64):
                for frac in (0, 0x3FF03FF):
                    pos = x << 26 | y << 10 | frac
                    for delta in (0, 1, 0x7FFFABCD, 0xFFFFFFFF):
                        v = (pos + delta) & 0xFFFFFFFF
                        dense = (v >> 26) | ((v >> 4) & 0xFC0)
                        sparse = (v >> 26) | (v & 0xFC00)
                        self.assertEqual(divmod(dense, 64), divmod(sparse, 1024))

    def test_span_entry_offsets(self):
        asm = flats.spans("")
        for name, stride in (("sparse", 24), ("shaded", 20)):
            group = asm.split(f"L{name}_bulk:\n")[1].split("lda 64(g0),g0")[0]
            self.assertEqual(len(group.splitlines()) * 4, 32 * stride)
            self.assertEqual(group.count("stos "), 32)
            self.assertIn(f"mulo {stride},r9,r9", asm)
