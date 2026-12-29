"""Offline gzip tests. The host checks need neither RTEMS nor Docker."""

import ctypes as c
import gzip
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest
import zlib

from ir960 import Pressure, compile_one
from modules import Module
from ports.rtems.gzip.prepare import HERE, cases
from ports.rtems.gzip.record import check_controls, records
from ports.rtems.gzip.tune import tables


def digest(b):
    return hashlib.sha256(b).hexdigest()


class GzipBenchmark(unittest.TestCase):
    def test_receipt(self):
        data = json.loads((HERE / "results.json").read_text())
        self.assertEqual(data["codec_sha256"], digest((HERE / "codec.c").read_bytes()))
        self.assertEqual(
            set(data["runs"]), {"gcc", "hot", "o3", "o3u", "ir", "resident"}
        )
        for r in data["runs"].values():
            self.assertEqual(set(r["cases"]), set(data["inputs"]))
            for phase in ("encode", "decode"):
                self.assertEqual(sum(v[phase] for v in r["cases"].values()), r[phase])
                self.assertGreater(r[phase], 0)
        for name, value in cases(bytes(4096)).items():
            if name != "binary":
                self.assertEqual(data["inputs"][name]["sha256"], digest(value))

    def test_tuned_receipt(self):
        before = json.loads((HERE / "results.json").read_text())
        after = json.loads((HERE / "tuned.json").read_text())
        check_controls(after, before)
        for v in ("ir", "resident"):
            row = after["runs"][v]
            self.assertLess(row["code_bytes"], before["runs"][v]["code_bytes"])
            self.assertEqual(set(row["cases"]), set(after["inputs"]))
            for phase in ("encode", "decode"):
                self.assertEqual(
                    sum(r[phase] for r in row["cases"].values()), row[phase]
                )
                for name, case in row["cases"].items():
                    self.assertLess(
                        case[phase], before["runs"][v]["cases"][name][phase]
                    )
                    if v == "ir":
                        self.assertLess(
                            case[phase], after["runs"]["o3u"]["cases"][name][phase]
                        )
        after["runs"]["hot"]["decode"] += 1
        with self.assertRaises(ValueError):
            check_controls(after, before)

    def test_compact_receipt(self):
        before = json.loads((HERE / "packed.json").read_text())
        after = json.loads((HERE / "compact.json").read_text())
        check_controls(after, before)
        row = after["runs"]["ir"]
        self.assertEqual(set(row["cases"]), set(after["inputs"]))
        for phase in ("encode", "decode"):
            self.assertEqual(sum(r[phase] for r in row["cases"].values()), row[phase])
            self.assertLess(row[phase], before["runs"]["ir"][phase])
        self.assertLess(row["code_bytes"], after["runs"]["o3u"]["code_bytes"])

    def test_compact_crc_and_slots(self):
        from jt_patterns import crc_constant, clear_halfword_slots

        init, table = crc_constant("Ltest")
        self.assertIn("lda Ltest,g2", init)
        words = [
            int(x, 16)
            for line in table.splitlines()
            if line.startswith(".long ")
            for x in line[6:].split(",")
        ]
        self.assertEqual(len(words), 256)
        # Compare every single byte with the host's public CRC interface.
        for b in range(256):
            self.assertEqual(
                (words[255 ^ b] ^ 0xFFFFFF) ^ 0xFFFFFFFF, zlib.crc32(bytes([b]))
            )
        for size in (0, 31, 33, 1 << 30):
            with self.assertRaises(ValueError):
                clear_halfword_slots("Lclear", size)

    def test_all_fixed_codes(self):
        encode, decode = tables()
        self.assertEqual((len(encode), len(decode)), (288, 512))
        for index, result in enumerate(decode):
            x = int(f"{index:09b}"[::-1], 2)
            if x < 96:
                symbol, width = (x >> 2) + 256, 7
            elif x < 384:
                symbol, width = (x >> 1) - 48, 8
            elif x < 400:
                symbol, width = (x >> 1) + 88, 8
            else:
                symbol, width = x - 256, 9
            self.assertEqual(result, width << 9 | symbol)
            self.assertEqual(encode[symbol], width << 9 | (index & ((1 << width) - 1)))

    def test_trace_order_and_padding(self):
        [row] = list(
            records("codec 2 00001000 00002000 00001000 1 101 5 00088b1faaaaaa42")
        )
        self.assertEqual(row, (2, 4096, 8192, 4096, 1, 101, b"\x1f\x8b\x08\x00B"))

    def test_shift_counts_are_for_reviewed_modules(self):
        text = """func f(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i32 = And %1, 31
  %3:i32 = Shr %0, %2
  %4:i32 = Shl %3, %2
  Ret %4
}"""
        with self.assertRaises(ValueError):
            compile_one(text, "f", "ii", internal=True)
        asm = Module().compile(text, "f", "ii", digest(text.encode()), {}, {})
        self.assertIn("shro ", asm)
        self.assertIn("shlo ", asm)

    def test_extra_registers_across_call(self):
        lines = ["func f(i32) -> i32 {", "b0:", "  %0:i32 = Arg #0"]
        lines += [f"  %{i}:i32 = Load.i32 %{i - 1}" for i in range(1, 11)]
        lines.append("  %11:i32 = Call @other %10")
        lines += [f"  %{11 + i}:i32 = Xor %{10 + i}, %{i}" for i in range(1, 11)]
        body = "\n".join(lines + ["  Ret %21", "}"])
        args = (body, "f", "i", digest(body.encode()), {"other": ("i", "i32")}, {})
        with self.assertRaises(Pressure):
            Module().compile(*args)
        asm = Module(extra_locals=True).compile(*args)
        for local in ("r3", "r13"):
            self.assertIn(local, asm)
        indirect = body.replace("other", "ir_indirect0")
        with self.assertRaises(Pressure):
            Module(extra_locals=True).compile(
                indirect,
                "f",
                "i",
                digest(indirect.encode()),
                {"ir_indirect0": ("i", "i32")},
                {},
            )


@unittest.skipUnless(shutil.which("cc"), "requires a host C compiler")
class Codec(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        lib = Path(tmp.name) / "codec.so"
        subprocess.run(
            [
                "cc",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O2",
                "-shared",
                "-fPIC",
                str(HERE / "codec.c"),
                "-o",
                str(lib),
            ],
            check=True,
        )
        cls.lib = c.CDLL(str(lib))

    def roundtrip(self, data):
        src = (c.c_uint * 1024)()
        buf = (c.c_uint * 2048)()
        dst = (c.c_uint * 1024)()
        scratch = (c.c_uint * 1024)()
        c.memmove(src, data, len(data))
        size = self.lib.gz_encode(src, len(data), buf, scratch)
        self.assertTrue(20 <= size <= 8192)
        member = bytes(buf)[:size]
        self.assertEqual(gzip.decompress(member), data)
        self.assertEqual(self.lib.gz_decode(buf, size, dst, scratch), 1)
        self.assertEqual(bytes(dst)[: len(data)], data)
        c.cast(buf, c.POINTER(c.c_ubyte))[size - 8] ^= 1
        self.assertEqual(self.lib.gz_decode(buf, size, dst, scratch), 0)
        return member

    def test_boundaries(self):
        rng = random.Random(960)
        for n in (
            0,
            1,
            2,
            3,
            7,
            8,
            15,
            16,
            31,
            32,
            63,
            64,
            127,
            128,
            255,
            256,
            257,
            258,
            259,
            260,
            4095,
            4096,
        ):
            with self.subTest(n=n):
                self.roundtrip(b"A" * n)
                self.roundtrip(bytes(rng.getrandbits(8) for _ in range(n)))
        self.roundtrip(bytes(range(256)) * 16)

    def test_measured_streams(self):
        data = json.loads((HERE / "results.json").read_text())
        for name, value in cases(bytes(4096)).items():
            if name != "binary":
                self.assertEqual(
                    digest(self.roundtrip(value)), data["inputs"][name]["gzip_sha256"]
                )

    def test_external_fixed_block(self):
        text = b"external fixed block " * 180
        z = zlib.compressobj(6, zlib.DEFLATED, 31, 8, zlib.Z_FIXED)
        member = z.compress(text) + z.flush()
        self.assertEqual(member[10] & 7, 3)
        buf = (c.c_uint * 2048)()
        c.memmove(buf, member, len(member))
        dst = (c.c_uint * 1024)()
        self.assertEqual(
            self.lib.gz_decode(buf, len(member), dst, (c.c_uint * 1024)()), 1
        )
        self.assertEqual(bytes(dst)[: len(text)], text)
