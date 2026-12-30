"""Offline checks for the returning RTEMS application timing records."""

import json
import statistics
import unittest
from pathlib import Path

from experiments.ftlc055.card.measure import batch_times


class CardTests(unittest.TestCase):
    def test_batch_times(self):
        record = json.loads(
            (
                Path(__file__).resolve().parents[1] / "results/card055/gzip.json"
            ).read_text()
        )
        self.assertTrue(record["passed"])
        self.assertEqual(record["return_word"], "0x96010555")
        self.assertEqual(record["flash_writes"], 0)
        times = batch_times(record["samples"])
        self.assertEqual(times, record["batch_ms"])
        for name, rows in times.items():
            self.assertEqual(len(rows), 4)
            self.assertEqual(statistics.median(rows), record["median_batch_ms"][name])
        with self.assertRaises(ValueError):
            batch_times(record["samples"][1:])

    def test_delivery_intervals(self):
        import hashlib
        from tempfile import TemporaryDirectory

        from experiments.ftlc055.card.doom.summary import summarize

        frames = [
            {"frame": i, "hash": str(i), "render_steps": i == 9} for i in range(1, 11)
        ]
        digest = hashlib.sha256(b"12345678910").hexdigest()
        oracle = {"wad_sha256": "wad", "doom": {"10": {"hashes_sha256": digest}}}
        row = {
            "frames": 10,
            "checked_frames": 10,
            "flash_writes": 0,
            "checksum_interval": 1,
            "return_word": "0x9601b001",
            "engine_return": "0x454e4702",
            "wad_sha256": "wad",
            "hashes_sha256": digest,
            "boot_id": "example",
            "frame_ns": [1000] * 7 + [20000000, 30000000],
        }
        with TemporaryDirectory() as tmp:
            trace, receipt = Path(tmp) / "trace", Path(tmp) / "receipt"
            trace.write_text(json.dumps({"per_frame": frames}))
            receipt.write_text(json.dumps(row))
            report = summarize(trace, receipt, oracle)
            self.assertEqual(report["fps_3d"], 50)
            self.assertEqual(report["fps_window"], 40)
            for change in (
                {"checked_frames": 9},
                {"hashes_sha256": "bad"},
                {"frame_ns": []},
            ):
                receipt.write_text(json.dumps(row | change))
                with self.assertRaises(ValueError):
                    summarize(trace, receipt, oracle)

    def test_doom_hardware_receipts(self):
        from experiments.ftlc055.card.doom.summary import summarize

        results = Path(__file__).resolve().parents[1] / "results"
        oracle = json.loads((results / "ftlc055.json").read_text())
        boots = set()
        for n in (640, 2000):
            for variant in ("o3", "port"):
                with self.subTest(n=n, variant=variant):
                    path = results / "card055" / f"doom-{variant}-{n}.json"
                    row = json.loads(path.read_text())
                    self.assertEqual(row["frames"], n)
                    self.assertEqual(row["card"]["ids"], [0x1069, 0x50, 0x1069, 0x54])
                    self.assertIsNone(row["card"]["driver"])
                    self.assertTrue(row["cache_upper"] and row["engine_cached"])
                    self.assertEqual(row["host_frame_fnv"], "native")
                    self.assertNotIn(row["boot_id"], boots)
                    boots.add(row["boot_id"])
                    summary = summarize(None, path, oracle)
                    reference = oracle["doom"][str(n)]["runs"][variant]
                    self.assertEqual(
                        summary["selected"], reference["complete_3d"]["frames"]
                    )
                    self.assertGreater(summary["fps_3d"], 0)
                    self.assertGreater(summary["fps_window"], 0)
