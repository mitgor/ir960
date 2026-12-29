"""Both Doom scripts must meet all three criteria in the same build."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.jt.icache.lower import FIELDS, layout, relative
from experiments.jt.icache.record import choose, VARIANTS


def route():
    return dict(
        compact_imiss=105,
        runs={
            key: dict(
                complete_3d=dict(
                    median_host_fps=99.0, median_steps=299999, imiss=100 + i
                )
            )
            for i, key in enumerate((*VARIANTS, "next"))
        },
    )


class CacheStudy(unittest.TestCase):
    def test_gate(self):
        for metric, value in [
            ("median_host_fps", 98.99),
            ("median_steps", 300000),
            ("imiss", 106),
        ]:
            routes = {n: route() for n in ("640", "2000")}
            self.assertEqual(choose(routes), "tag")
            routes["640"]["runs"]["tag"]["complete_3d"][metric] = value
            self.assertEqual(choose(routes), "local")
            routes["2000"]["runs"]["local"]["complete_3d"][metric] = value
            self.assertEqual(choose(routes), "next")

    def test_pre_regression_ceiling(self):
        routes = {n: route() for n in ("640", "2000")}
        routes["640"]["compact_imiss"] = 99
        self.assertEqual(choose(routes), "next")
        del routes["640"]
        with self.assertRaises(ValueError):
            choose(routes)

    def test_offset_validation(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "app.map"
            for base, move in [(4096, 0), (4096, 4), (4100, 0)]:
                path.write_text(
                    "".join(
                        f" {base + off + (move if name == '_worldlow' else 0):#x}  {name}\n"
                        for name, off in FIELDS.items()
                    )
                )
                if move or base % 8:
                    with self.assertRaises(ValueError):
                        layout(path)
                else:
                    self.assertEqual(layout(path), base)

    def test_relative(self):
        self.assertEqual(
            relative("ld _worldtop,r3\nst r3,_worldlow\nld _other,r4", "r12"),
            "ld 4(r12),r3\nst r3,84(r12)\nld _other,r4",
        )
        with self.assertRaises(AssertionError):
            relative("mov 0,r12", "r12")
