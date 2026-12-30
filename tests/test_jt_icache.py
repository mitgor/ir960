"""Both Doom scripts must meet all criteria in the same build."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.jt.icache.balance import dispatch
from experiments.jt.icache.live import columns, spans, sparse_offset
from experiments.jt.icache.live_report import evaluate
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
    def test_balanced_dispatch(self):
        for width in range(1, 161):
            start, vertical, plain = dispatch(width)
            for ptr, step in [(vertical, 16), (plain, 28)]:
                self.assertEqual(ptr % step, 0)
                skip = ptr // step
                self.assertIn(skip, range(8))
                addresses = [
                    addr + 2 * k
                    for addr in range(start, 160, 16)
                    for k in range(skip if addr == start else 0, 8)
                ]
                self.assertEqual(addresses, list(range(160 - 2 * width, 160, 2)))
        for width in (0, 161):
            with self.assertRaises(ValueError):
                dispatch(width)

    def test_balanced_selection(self):
        routes = {n: route() for n in ("640", "2000")}
        for r in routes.values():
            runs = r["runs"]
            runs["sparse"] = runs.pop("next")
            runs["balance"] = runs.pop("tag")
            runs["sparse"]["complete_3d"].update(dmiss_rd=10, dmiss_wr=10)
            runs["balance"]["complete_3d"].update(dmiss_rd=11, dmiss_wr=8)

        def selected():
            return choose(routes, ("balance",), control="sparse", reduce_data=True)

        self.assertEqual(selected(), "balance")
        candidate = routes["2000"]["runs"]["balance"]["complete_3d"]
        candidate["dmiss_wr"] = 9
        self.assertEqual(selected(), "sparse")
        candidate.update(dmiss_wr=8, median_host_fps=98.999)
        self.assertEqual(selected(), "sparse")

    def test_wide_loop_progress(self):
        for metric, fail in (
            ("median_host_fps", 98.999),
            ("imiss", 102),
            ("median_steps", 300000),
        ):
            routes = {n: route() for n in ("640", "2000")}
            for r in routes.values():
                r["compact_imiss"] = 99
                runs = r["runs"]
                runs["live"] = runs.pop("tag")
                for run in runs.values():
                    run["complete_3d"]["frames"] = 20
            result = dict(doom=routes, selected=choose(routes, ("live",)))
            evaluate(result)
            self.assertTrue(result["both_improved"])
            self.assertEqual(result["selected"], "next")
            routes["2000"]["runs"]["live"]["complete_3d"][metric] = fail
            evaluate(result)
            self.assertFalse(result["both_improved"])

    def test_column_loads(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            p = root / "R_DrawColumnLow.s"
            repeat = "ldq Lrepeat_size[r8*16],r8\n"
            unit = "ldq Lunit_size[g5*16],r8\n"
            p.write_text(repeat + 6 * unit)
            columns(root)
            self.assertEqual(p.read_text(), repeat + 6 * unit.replace("ldq", "ldt"))
            with self.assertRaises(ValueError):
                columns(root)

    def test_sparse_offsets(self):
        for width in range(1, 161):
            adjust, target = sparse_offset(width)
            self.assertEqual(target % 28, 0)
            skip = target // 28
            self.assertIn(skip, range(32))
            stores = [
                offset + 2 * pixel
                for offset in range(adjust, 320, 64)
                for pixel in range(skip if offset == adjust else 0, 32)
            ]
            self.assertEqual(stores, list(range(320 - 2 * width, 320, 2)))
        for bad in (0, 161):
            with self.assertRaises(ValueError):
                sparse_offset(bad)

    def test_span_table_shape(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            p = root / "R_MapPlane.s"
            p.write_text(".long 0,_ir_bulk+20,64512,1\n" * 160)
            with self.assertRaises(ValueError):
                spans(root)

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
