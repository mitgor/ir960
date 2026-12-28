"""Protect the preferred JT images and check each Doom route independently."""

from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

from experiments.jt.data.regression import compare

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "experiments/jt/data"
REPORT = ROOT / "results/jt-data.json"


class Regression(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(REPORT.read_text())

    def test_recorded_decision(self):
        general = compare(self.report, "cost-auto", "new")
        self.assertEqual(general["flagged_routes"], [])
        proposed = compare(self.report, "hybrid-auto", "data")
        self.assertEqual(proposed["flagged_routes"], ["640", "2000"])
        for route in proposed["routes"].values():
            self.assertEqual(route["reasons"], ["FPS"])
        self.assertFalse(
            compare(self.report, "hybrid-auto", "data", 2)["flagged_routes"]
        )

    def test_no_averaging_across_routes(self):
        runs = self.report["doom"]["640"]["runs"]
        runs["hybrid-auto"]["complete_3d"]["median_host_fps"] = 100
        runs["data"]["complete_3d"]["median_host_fps"] = 99
        result = compare(self.report, "hybrid-auto", "data")
        self.assertEqual(result["flagged_routes"], ["2000"])
        runs["data"]["complete_3d"]["median_steps"] += 1
        result = compare(self.report, "hybrid-auto", "data")
        self.assertEqual(result["routes"]["640"]["reasons"], ["instructions"])

    def test_invalid_comparison(self):
        for limit in (-1, 100, float("nan")):
            with self.assertRaises(ValueError):
                compare(self.report, "hybrid-auto", "data", limit)
        view = self.report["doom"]["2000"]["runs"]["new"]["complete_3d"]
        view["frames"] -= 1
        with self.assertRaises(ValueError):
            compare(self.report, "cost-auto", "new")

    def test_cli_status(self):
        for baseline, candidate, expected in (
            ("cost-auto", "new", 0),
            ("hybrid-auto", "data", 1),
            ("missing", "new", 2),
        ):
            run = subprocess.run(
                [sys.executable, DATA / "regression.py", REPORT, baseline, candidate],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, expected, run.stderr)

    @unittest.skipUnless(shutil.which("bash"), "requires Bash")
    def test_timing_order_and_opt_in(self):
        with tempfile.TemporaryDirectory() as temp:
            stub = Path(temp) / "experiments/jt/cost/time.sh"
            stub.parent.mkdir(parents=True)
            stub.write_text('echo "$@"\n')
            for flags in ([], ["--experimental-data-placement"]):
                output = subprocess.check_output(
                    ["bash", DATA / "time.sh", "build", *flags], cwd=temp, text=True
                )
                first, second = [line.split() for line in output.splitlines()]
                self.assertEqual(first[:2], ["build", "1"])
                self.assertEqual(second[:2], ["build", "2"])
                self.assertEqual(second[2:], list(reversed(first[2:])))
                self.assertIn("hybrid-auto", first)
                self.assertIn("new", first)
                self.assertEqual("data" in first, bool(flags))
