"""Regression tests for the RTEMS specializations and C bootstrap."""

import ctypes as c
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from i960fast import CPU
from ports.rtems.selfhost.build import source
from ports.rtems.nine.tune import DIGESTS, tune
from ports.rtems.nine.record import nine

PORT = Path(__file__).resolve().parents[1] / "ports/rtems"


class Nine(unittest.TestCase):
    def test_pinned_inputs(self):
        self.assertEqual(len(DIGESTS), 9)
        for name in DIGESTS:
            with self.assertRaisesRegex(ValueError, "unreviewed assembly"):
                tune(name, "ret")
        self.assertEqual(tune("_Workspace_Handler_initialization", "old"), "old")

    def test_receipts(self):
        base = json.loads((PORT / "ten/results.json").read_text())
        result = json.loads((PORT / "nine/results.json").read_text())
        self.assertEqual(sum(result["checks"].values()), 941)
        for key in ("all_o2", "all_unrolled"):
            row = result[key]
            self.assertEqual(
                row["nine"],
                dict(
                    previous=nine(base["ir_" + key]),
                    gcc=nine(base[key]),
                    tuned=nine(row),
                ),
            )
            for name in DIGESTS:
                now = row["functions"][name]
                for variant in (key, "ir_" + key):
                    ref = base[variant]["functions"][name]
                    self.assertEqual(now["entries"], ref["entries"])
                    self.assertLess(now["instructions"], ref["instructions"])


@unittest.skipUnless(shutil.which("cc"), "requires a host C compiler")
class Bootstrap(unittest.TestCase):
    registers = False
    receipts = PORT / "selfhost"

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        seed = Path(tmp.name) / "seed.c"
        seed.write_text(source(cls.registers))
        lib = seed.with_suffix(".so")
        subprocess.run(
            [
                "cc",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fPIC",
                "-shared",
                str(seed),
                "-o",
                str(lib),
            ],
            check=True,
        )
        cls.compile = c.CDLL(str(lib)).ir960_compile_c
        cls.compile.argtypes = [c.POINTER(c.c_uint)]
        cls.compile.restype = c.c_uint

    def emit(self, text):
        m = (c.c_uint * 36001)()
        m[36000] = 0x12345678
        m[2048 : 2048 + len(text)] = list(text.encode())
        n = self.compile(m)
        self.assertEqual(m[36000], 0x12345678)
        self.assertLessEqual(n, 12000)
        return b"".join(w.to_bytes(4, "little") for w in m[24000 : 24000 + n]), 4 * (
            m[10] - 24000
        )

    def test_both_rtems_images_match_host(self):
        code, entry = self.emit(source(self.registers))
        program, _ = self.emit((PORT / "selfhost/sample.c").read_text())
        for build in ("bootstrap", "resident"):
            r = json.loads((self.receipts / f"{build}.json").read_text())
            self.assertEqual(
                r["source_sha256"],
                hashlib.sha256(source(self.registers).encode()).hexdigest(),
            )
            self.assertEqual(
                r["generation_sha256"], [hashlib.sha256(code).hexdigest()] * 3
            )
            self.assertEqual(r["entry_offset"], entry)
            self.assertEqual(r["program_sha256"], hashlib.sha256(program).hexdigest())

    def test_recursion_forward_calls_and_precedence(self):
        code, entry = self.emit("""
unsigned fact(unsigned a);
unsigned next(unsigned n) { return fact(n-1); }
unsigned fact(unsigned n) {
    if (n <= 1) return 1;
    return n * next(n);
}
unsigned test(unsigned n) { return fact(n) + 2 * 3; }
""")
        cpu = CPU(0x20000, 0x1000, 0x1000)
        cpu.mem[0x1000 : 0x1000 + len(code)] = code
        cpu.r[31], cpu.r[1] = 0x2000, 0x2040
        cpu.r[16] = 6
        cpu.run(0x1000 + entry, 4000)
        self.assertEqual(cpu.r[16], 726)
        self.assertEqual(cpu.r[1], 0x2040)

    def test_reject(self):
        for text in (
            "/*",
            "unsigned f(unsigned n) { return x; }",
            "unsigned f(unsigned n) { return missing(n); }",
            "unsigned f(unsigned n) { return f(n,n); }",
            "unsigned f(unsigned n) { return 1; }" * 2,
            "unsigned f(unsigned a) { return " + "(" * 60 + "a" + ")" * 60 + "; }",
            "unsigned f(unsigned n) { " + "n=n+1;" * 2600 + "return n; }",
        ):
            with self.subTest(prefix=text[:48]):
                self.assertFalse(self.emit(text)[0])


class RegisterBootstrap(Bootstrap):
    registers = True
    receipts = PORT / "selfhost/registers"

    def test_spills_and_relocation(self):
        # Exceed the ten available registers and exercise data words that
        # look like branch and call instructions to the relocation pass.
        code, entry = self.emit("""
unsigned inc(unsigned a) { return a+1; }
unsigned test(unsigned n) {
    unsigned a; unsigned b; unsigned c; unsigned d;
    unsigned e; unsigned f; unsigned g; unsigned h;
    unsigned i; unsigned j; unsigned k; unsigned x;
    a=1; b=2; c=3; d=4; e=5; f=6; g=7; h=8; i=9; j=10; k=11;
    x=0x08000004;
    while (n) {
        if (n == 2) x=x+0x09000000;
        x=inc(x+a+b+c+d+e+f+g+h+i+j+k);
        n=n-1;
    }
    return x;
}
""")
        self.assertTrue(code)
        for start in (0x1000, 0x1080):
            cpu = CPU(0x20000, 0x1000, 0x1000)
            cpu.mem[start : start + len(code)] = code
            cpu.r[31], cpu.r[1] = 0x2000, 0x2040
            cpu.r[16] = 4
            cpu.run(start + entry, 4000)
            self.assertEqual(cpu.r[16], 0x11000004 + 4 * 67)
