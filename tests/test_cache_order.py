"""Small cache traces with known scores, independent of the Doom trees."""

from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from tools.cache_order import objects, plan, search_orders

ROOT = Path(__file__).resolve().parents[1]


class InputMap(unittest.TestCase):
    def test_map_and_object_must_agree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            link = root / "test.map"
            link.write_text(
                "LOAD a\nLOAD b\nLOAD c\n"
                " .text 0x0 0x10 a\n .text 0x10 0x10 b\n .text 0x20 0x10 c\n"
            )
            data = bytearray(160)
            data[:6] = b"\x7fELF\1\1"
            struct.pack_into("<HH", data, 16, 1, 19)
            struct.pack_into("<I", data, 32, 52)
            struct.pack_into("<HH", data, 46, 40, 2)
            struct.pack_into("<10I", data, 92, 0, 1, 6, 0, 144, 16, 0, 0, 16, 0)
            for name in "abc":
                (root / name).write_bytes(data)
            self.assertEqual(
                list(objects(link, root)),
                [(name, i, 1, 1) for i, name in enumerate("abc")],
            )
            for field, value in [(18, 62), (92 + 20, 8), (92 + 32, 8), (92 + 32, 48)]:
                bad = data.copy()
                bad[field] = value
                (root / "c").write_bytes(bad)
                with self.assertRaises(ValueError):
                    list(objects(link, root))
            link.write_text(link.read_text().replace("LOAD b", "LOAD a"))
            with self.assertRaisesRegex(ValueError, "unique"):
                list(objects(link, root))


@unittest.skipUnless(
    shutil.which("c++") and sys.byteorder == "little",
    "requires little-endian C++17 host",
)
class CacheOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.solver = Path(temp.name) / "order"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                ROOT / "tools/cache_order.cpp",
                "-o",
                cls.solver,
            ],
            check=True,
        )
        cls.rows = [("base", 0, 512, 1), ("middle", 512, 512, 1), ("tail", 1024, 1, 1)]

    def test_conflict(self):
        trace = struct.pack("<3I", 0, 512, 1024) * 8
        zero = plan(self.rows, trace, 0, self.solver)
        self.assertEqual(zero["original_misses"], 24)
        self.assertEqual(zero["order"], ["base", "middle", "tail"])
        improved = plan(self.rows, trace, 64, self.solver)
        self.assertEqual(improved["order"], ["base", "tail", "middle"])
        self.assertEqual(improved["predicted_misses"], 3)
        self.assertEqual(improved["span_bytes"], 1025 * 16)
        self.assertEqual(plan(self.rows, trace, 64, self.solver), improved)

    def test_multiple_starts(self):
        trace = struct.pack("<3I", 0, 512, 1024) * 8
        baseline = plan(self.rows, trace, 8, self.solver)
        self.assertEqual(search_orders(self.rows, trace, 8, self.solver, 1), baseline)
        best = search_orders(self.rows, trace, 8, self.solver, 6)
        self.assertEqual(best, search_orders(self.rows, trace, 8, self.solver, 6))
        self.assertEqual(best["scores"][0], baseline["predicted_misses"])
        self.assertEqual(best["predicted_misses"], min(best["scores"]))
        self.assertEqual(best["seed"], 960 + best["scores"].index(min(best["scores"])))
        for invalid in (0, 65):
            with self.assertRaises(ValueError):
                search_orders(self.rows, trace, 8, self.solver, invalid)

    def test_preserve_size_and_alignment(self):
        rows = [("base", 0, 512, 1), ("aligned", 512, 512, 2), ("tail", 1024, 1, 1)]
        trace = struct.pack("<3I", 0, 512, 1024) * 8
        self.assertEqual(plan(rows, trace, 64, self.solver)["predicted_misses"], 24)

    def test_reject_bad_trace(self):
        rows = [("base", 0, 1, 1), ("aligned", 2, 1, 2), ("tail", 3, 1, 1)]
        for trace in (b"", b"\x00", struct.pack("<I", 1), struct.pack("<I", 4)):
            with self.assertRaises(subprocess.CalledProcessError):
                plan(rows, trace, 10, self.solver)
