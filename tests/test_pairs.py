"""Schedule and boundary regressions for the opt-in paired-pixel study."""

import re
import tempfile
import unittest
from itertools import product
from pathlib import Path

from experiments.pairs import lower, record, walls


class Pairs(unittest.TestCase):
    def test_require_exact_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cross").mkdir()
            (root / "cross/R_DrawColumnLow.cross.s").write_text("unreviewed")
            with self.assertRaises(ValueError):
                lower.generate(root)

    def test_fixed_copy_exact_accesses(self):
        for size, alignment in product((12, 39), range(4)):
            seq = lower.fixed_copy(size, alignment).splitlines()
            offset = 0
            self.assertEqual(seq.pop(), "ret")
            for load, store in zip(seq[::2], seq[1::2]):
                suffix, disp = re.fullmatch(r"ld(os|ob|) (\d*)\(g1\),g5", load).groups()
                self.assertEqual(store, f"st{suffix} g5,{disp}(g0)")
                self.assertEqual(offset, int(disp or 0))
                width = {"os": 2, "ob": 1, "": 4}[suffix]
                self.assertEqual((alignment + offset) % width, 0)
                offset += width
            self.assertEqual(offset, size)

    def test_byte_copy_back_edge_does_not_retest_payload_bit(self):
        p = "Ldoom_nl_memcpy_b"
        result = lower.copy(f"mov g0,g3\n{p}4:\nldob (g1),g4\ncmpoble 4,g2,{p}4\n")
        self.assertIn(f"{p}4_byte:\nldob (g1),g4\ncmpoble 4,g2,{p}4_byte\n", result)
        self.assertIn(f"bbs 0,g4,{p}4_byte", result)

    def test_post_clamp_guard(self):
        edge = (0, 1, 126 << 16, 127 << 16, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF)
        for start, step, length, n in product(
            edge,
            (0, 1, 65536, 0x7FFFFF, 0x800000, 0xFFFFFFFF),
            (1, 127, 255),
            (1, 7, 8, 199, 200),
        ):
            last = (start + (n - 1) * step) & 0xFFFFFFFF
            if (
                start < 2**31
                and step <= 0x7FFFFF
                and start >> 16 < length
                and last >> 16 < length
                and last < 2**31
            ):
                self.assertLess(start + (n - 1) * step, length << 16)

    def test_texture_runs_match_scalar_across_wrap(self):
        for start, step, n in product(
            (0, 65535, 0x7FFFFF, 0x80000000, 0xFFFFFFFF),
            (1, 4096, 5461, 5462, 11264),
            (12, 13, 31, 200),
        ):
            pos = (start << 9) & 0xFFFFFFFF
            delta = step << 9
            indices = []
            while len(indices) < n:
                run = min(12, n - len(indices), 1 + ((~pos) & 0x1FFFFFF) // delta)
                indices.extend([pos >> 25] * run)
                pos = (pos + run * delta) & 0xFFFFFFFF
            self.assertEqual(
                indices, [((start + i * step) >> 16) & 127 for i in range(n)]
            )

    def test_tail_entry_offsets(self):
        for n in range(1, 321):
            for width, stride in ((8, 320), (16, 2)):
                skip = (-n) % width
                addresses = [
                    (i + j - skip) * stride
                    for i in range(0, n + skip, width)
                    for j in range(skip if not i else 0, width)
                ]
                self.assertEqual(addresses, [i * stride for i in range(n)])

    def test_cache_guards_and_record_limits(self):
        asm = walls.cache("_AM_drawWalls:\nret\n")
        for key in walls.keys:
            self.assertIn(f"ld _{key},r5", asm)
        self.assertIn("ld 68(r5),r5", asm)
        self.assertIn("ld 976(r4),r7", asm)
        self.assertIn("ld 1324(r4),r7", asm)
        self.assertIn("cmpobl r4,r6,LAM_drawWalls_b0_publish\nmov 0,r4", asm)
        self.assertIn("ldq (r4),r8\nstob r9,(r5)[r8*1]\nstob r11,(r5)[r10*1]", asm)

    def test_charge_internal_labels_without_counting_calls(self):
        labels = [
            "_doom_nl_memcpy",
            "Ldoom_nl_memcpy_b_12",
            "Ldoom_nl_memcpy_b_general",
            "_other",
        ]
        selected, other = record.attribute(
            [
                dict(name=name, insns=i + 1, entries=1, loads=2, stores=3, branches=4)
                for i, name in enumerate(labels)
            ]
        )
        self.assertEqual(
            selected["doom_nl_memcpy"],
            dict(insns=6, entries=1, loads=6, stores=9, branches=12),
        )
        self.assertEqual(other, [("_other", 1, 4)])
