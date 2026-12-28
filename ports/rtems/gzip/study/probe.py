"""Isolated Jx experiments against the pinned gzip-opt assembly, never a build default."""

from pathlib import Path
import hashlib
import json
import re
import shutil
import sys

from jt_patterns import crc_setup, crc_words
from ports.rtems.ten.loops import change
from ports.rtems.gzip.record import check_controls

PIN = "20acc6baa605f7912ea5c6a65d138680af0dd2aa1cc266042127a6feaff8a7f8"


def setup(s):
    init, data = crc_setup("Lcrc_")
    return change(s, "ldconst 0x1db71064,r13", "Lgz_crc_b2:", init) + data


def stream(s):
    return change(
        s, "Lgz_crc_b5:", "Lgz_crc_b7:", crc_words("Lgz_crc_b5", "Lgz_crc_b6")
    )


def literals(s):
    # The 9-bit payload fits 0..287. Only symbols with bit 8 set
    # can terminate the stream, denote a match, or be reserved.
    s = change(
        s,
        "ldconst 0x100,r14\ncmpobe g7,r14,Lgz_unpack_b46",
        "Lgz_unpack_b10:",
        "bbs 8,g7,Lgz_unpack_b16\n",
    )
    return change(
        s,
        "Lgz_unpack_b16:",
        "Lgz_unpack_b18:",
        """cmpobl g6,g1,Lgz_unpack_b2
b Lgz_unpack_b41
Lgz_unpack_b16:
ldconst 0x100,r14
cmpobe g7,r14,Lgz_unpack_b46
ldconst 0x11d,r14
cmpobg g7,r14,Lgz_unpack_b45
cmpobe g7,r14,Lgz_unpack_b23
""",
    )


def match(s):
    # Entry requires i+2<n and prev<i. Avoid unaligned word loads
    # and retain a hard stop before either byte pointer leaves input.
    return change(
        s,
        "Lgz_block_b9:",
        "Lgz_block_b15:",
        """Lgz_block_b9:
subo 1,r10,g0
addo r4,g0,g0
addo r4,r8,g2
subo r8,r5,g3
ldconst 258,g4
cmpo g3,g4
sell g4,g3,g3
addo g2,g3,g3
Lmatch:
ldob (g2),g4
ldob (g0),g5
addo 1,g0,g0
cmpobne g4,g5,Lmatch_done
addo 1,g2,g2
cmpobne g2,g3,Lmatch
Lmatch_done:
subo r4,g2,r9
subo r8,r9,r9
""",
    )


def reject(s):
    # g3 still holds the first byte if the hash product goes to r9.
    # Only matching first bytes pay for min(n-i,258) and the loop.
    s = change(
        s,
        "mulo r14,g3,g3\naddo g4,g3,g3",
        "mulo 31,g2,g2\naddo g2,g3,g2",
        "mulo r14,g3,r9\naddo g4,r9,r9\n",
    )
    s = s.replace("mulo 31,g2,g2\naddo g2,g3,g2", "mulo 31,g2,g2\naddo g2,r9,g2")
    s = change(
        s,
        "Lgz_block_b9:",
        "subo r8,r5,g3\nldconst 258,g4",
        """Lgz_block_b9:
subo 1,r10,g0
addo r4,g0,g0
ldob (g0),g4
addo r4,r8,g2
cmpobne g4,g3,Lgz_block_b16
""",
    )
    return s.replace("Lmatch:\n", "addo 1,g0,g0\naddo 1,g2,g2\nLmatch:\n")


def selects(s):
    # Jx §5.3.1.5 recommends this for materialized boolean results.
    s, count = re.subn(r"^test(e|ge|l) ([rg]\d+)$", r"sel\1 0,1,\2", s, flags=re.M)
    if count != 5:
        raise ValueError("unexpected test sites")
    return s


STEPS = (setup, stream, literals, match, reject, selects)


def generate(root):
    base = root / "gzip-opt"
    asm = (base / "ir.s").read_text()
    if hashlib.sha256(asm.encode()).hexdigest() != PIN:
        raise ValueError("recheck assembly and register lifetimes")
    for step in STEPS:
        asm = step(asm)
        out = root / ("jx-" + step.__name__)
        out.mkdir(exist_ok=True)
        for f in (
            "app.c",
            "data.h",
            "bench.ld",
            "compiler.bin",
            "seed.bin",
            "resident.s",
        ):
            shutil.copyfile(base / f, out / f)
        (out / "ir.s").write_text(asm)


def summarize(root):
    baseline = json.loads((Path(__file__).parent.parent / "tuned.json").read_text())
    rows = {}
    for step in STEPS:
        d = root / ("jx-" + step.__name__)
        report = json.loads((d / "results.json").read_text())
        check_controls(report, baseline)
        if report["runs"]["resident"] != baseline["runs"]["resident"]:
            raise ValueError("resident control changed")
        rows[step.__name__] = dict(
            assembly_sha256=hashlib.sha256((d / "ir.s").read_bytes()).hexdigest(),
            image_sha256=report["image_sha256"],
            **report["runs"]["ir"],
        )
    (root / "jx-study.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2:] == ["--results"]:
        summarize(root)
    else:
        generate(root)
        print(" ".join(step.__name__ for step in STEPS))
