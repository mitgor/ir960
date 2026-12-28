"""RTEMS port checks that run without the cross-toolchain or external sources."""

from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from bench import DST
from ports.rtems.check import check_report, expected_chain
from ports.rtems.extract import split

ROOT = Path(__file__).resolve().parents[1]


class RtemsPort(unittest.TestCase):
    def test_sentinels(self):
        for count, first, last in [(0, DST + 4, DST), (1, DST + 32, DST + 32)]:
            data = expected_chain(count, 12, 32)
            self.assertEqual(struct.unpack_from("<III", data, 16), (first, 0, last))
            if count:
                self.assertEqual(struct.unpack_from("<II", data, 48), (DST + 4, DST))

    def test_stride_and_padding(self):
        data = expected_chain(3, 12, 36)
        self.assertEqual(struct.unpack_from("<II", data, 64), (DST + 60, DST + 36))
        self.assertEqual(data[72:76], b"\xa5" * 4)

    def test_worker_report(self):
        report = (
            "checkpoint native-report 0 0 0 0 4d455452 01960466 46600006 "
            "00000001 00000005 0000000b c071e300 1600a001 0 0 0 0\n"
        )
        check_report(report, 0xC071E300)
        for log in (
            "",
            report * 2,
            report.replace("00000005", "00000004"),
            report.replace("c071e300", "c071e290"),
        ):
            with self.assertRaises(ValueError):
                check_report(log, 0xC071E300)

    def test_missing_or_duplicate_definition(self):
        body = "void _Chain_Initialize(void)\n{\n}\n"
        for text in ("", body * 2):
            with self.assertRaisesRegex(ValueError, "expected one"):
                split(text)

    def test_failed_object_build_preserves_old_output(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "old.o"
            output.write_bytes(b"old")
            result = subprocess.run(
                [
                    ROOT / "ports/rtems/ir960-cc",
                    "-o",
                    output,
                    ROOT / "kernels.c",
                    "invalid:xyz",
                ],
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_bytes(), b"old")
            self.assertEqual(list(output.parent.iterdir()), [output])
