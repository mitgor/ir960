"""Checked late JT passes for the ten RTEMS substitutions and small gzip."""

import json
from pathlib import Path
import sys
import shutil
import hashlib

from jt_next import factor, strength, forward
from experiments.jt.sprint.lower import once, region


def codec(s):
    # r13 and r15 are unused throughout this private procedure, including
    # both successors of the collision test. Calls rotate the local window.
    start = s.index("_gz_block:\n")
    end = s.index("_gz_encode:\n")
    part = s[start:end]
    assert "r13" not in part and "r15" not in part
    part = once(
        part,
        "mov g0,r4\nmov g1,r5\nmov g2,r6\nmov g3,r7",
        "movq g0,r4\nldconst 251,r13\nldconst 1023,r15",
    )
    part = once(part, "ldconst 0xfb,r14\nmulo r14,r9,g0", "mulo r13,r9,g0")
    part = once(part, "ldconst 0x3ff,r14\nand r14,g0,g0", "and r15,g0,g0")
    # r9 still holds the first byte on a collision but not after the
    # match loop. Preserve the reload on that path and the two-byte tail.
    part = once(part, "cmpobe 0,r10,Lgz_block_b16", "cmpobe 0,r10,Lliteral_known")
    part = once(part, "cmpobne g4,r9,Lgz_block_b16", "cmpobne g4,r9,Lliteral_known")
    part = once(
        part,
        "ldob (r4)[r8*1],g2\nldos _gz_encode_table[g2*2],g3",
        "ldob (r4)[r8*1],r9\nLliteral_known:\nldos _gz_encode_table[r9*2],g3",
    )
    s = s[:start] + part + s[end:]
    # Reduce the copy trip counter to an end comparison. The scalar tail
    # consumes g5 modulo four. Do not widen overlapping LZ copies.
    s = once(
        s,
        "Lcopy_words:\n",
        "andnot 3,g5,r8\naddo r7,r8,r8\nand 3,g5,g5\nLcopy_words:\n",
    )
    s = once(s, "subo 4,g5,g5\ncmpoble 4,g5,Lcopy_words", "cmpobne r7,r8,Lcopy_words")
    # Rotate the two rolling input registers for the second output word.
    s = once(
        s,
        "Lcopy_join:\n",
        """cmpobg 8,g5,Lcopy_join
Ljoin_pair:
ld 4(r6),r13
shro r5,r12,g7
shlo r8,r13,r12
or r12,g7,g7
st g7,(r7)
ld 8(r6),r12
shro r5,r13,g7
shlo r8,r12,r13
or r13,g7,g7
st g7,4(r7)
addo 8,r6,r6
addo 8,r7,r7
subo 8,g5,g5
cmpoble 8,g5,Ljoin_pair
cmpobg 4,g5,Lcopy_end
Lcopy_join:
""",
    )
    return s


def kernel(unit, s):
    if unit == "wkspace":
        # g1 counts words. The original loop takes the residue.
        width = factor(256, 1, 6, lines=6)
        body = "movq 0,g4\nldconst %d,g3\ncmpobg g3,g1,Lws_quad\nLwide:\n" % (width * 4)
        body += "".join(f"stq g4,{16 * i}(g0)\n" for i in range(width))
        body += f"lda {16 * width}(g0),g0\nsubo g3,g1,g1\ncmpoble g3,g1,Lwide\ncmpobg 16,g1,Lws_words\n"
        s = once(s, "mov 0,g5\nmovl g4,g6\n", body)
    if unit == "thread":
        # 4096 / 16 chain records. g5 must remain the stored self pointer.
        width = factor(256, 4, 1, lines=9)
        for label, p, op in [
            ("Lpair", "g5", "stl g4,4(g5)"),
            ("Lscalar", "g0", "st g4,4(g0)\nst g0,8(g0)"),
        ]:
            body = f"addo 4,{p},g1\nst g1,({p})\n{op}\naddo 16,{p},{p}\n"
            s = region(
                s,
                label + ":\n",
                "cmpobne g2," + p + "," + label,
                label + ":\n" + body * width,
            )
    return "\n".join(forward(strength(s.splitlines()))) + "\n"


def prepare(r, out):
    inputs = json.loads(Path(__file__).with_name("sources.json").read_text())
    for file, h in inputs.items():
        assert hashlib.sha256((r / file).read_bytes()).hexdigest() == h, file
    for d in ("prior", "next", "codec", "cache"):
        (out / d).mkdir(exist_ok=True)
    for p in sorted(r / name for name in inputs if name.startswith("nine/")):
        shutil.copy(p, out / "prior")
        (out / "next" / p.name).write_text(kernel(p.stem, p.read_text()))
    for name in (
        "app.c",
        "bench.ld",
        "compiler.bin",
        "data.h",
        "resident.s",
        "seed.bin",
    ):
        shutil.copy(r / "gzip-compact" / name, out / "codec")
    (out / "codec/ir.s").write_text(codec((r / "gzip-compact/ir.s").read_text()))
    for name in ("boot.bin", "boot.sym"):
        shutil.copy(r / name, out)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
