"""Timing and selection for a data-only renderer change."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.jt.icache.offset_report import cpu_samples, evaluate


class DataPlacement(unittest.TestCase):
    def test_data_placement(self):
        ref = {
            "frames": 10,
            "median_steps": 299999,
            "steps": 2800000,
            "imiss": 110,
            "dmiss_rd": 80,
            "dmiss_wr": 30,
            "median_host_fps": 49.0,
        }
        for n in ("640", "2000"):
            for name, value in (
                ("imiss", 111),
                ("median_steps", 300000),
                ("steps", 2800001),
                ("dmiss_wr", 31),
                ("median_host_fps", 48.999),
            ):
                routes = {
                    k: {
                        "runs": {
                            "sparse": {"complete_3d": ref.copy()},
                            "offset": {"complete_3d": dict(ref, dmiss_rd=79)},
                        }
                    }
                    for k in ("640", "2000")
                }
                self.assertEqual(evaluate(routes), "offset")
                routes[n]["runs"]["offset"]["complete_3d"][name] = value
                self.assertEqual(evaluate(routes), "sparse")
        with self.assertRaises(ValueError):
            evaluate({"640": routes["640"]})

    def test_cpu_uses_complete_frame_interval(self):
        with TemporaryDirectory() as d:
            out = Path(d)
            frames = [{}] * 8 + [
                {"render_steps": 10, "cpu_ns": 5, "frame_ns": 10},
                {"render_steps": 0, "cpu_ns": 200, "frame_ns": 250},
                {"render_steps": 1, "cpu_ns": 3, "frame_ns": 6},
            ]
            (out / "offset.640.1.host").write_text("{}")
            (out / "offset.640.1.json").write_text(json.dumps({"per_frame": frames}))
            view = {"frames": 2, "elapsed_ns": [16]}
            stats = cpu_samples(out, "offset", "640", view)
            self.assertEqual(stats["trials"][0]["cpu_ns"], 8)
            self.assertEqual(stats["median_cpu_to_wall"], 0.5)
