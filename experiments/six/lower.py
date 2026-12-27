"""Late i960 passes over six pinned, freshly emitted IR960 definitions."""

import hashlib
import json
import re
import sys
from pathlib import Path

from experiments.next.redirect import redirect as thinker
from experiments.ten.redirect import redirect as tails
from validate import require

reviewed = json.loads(Path(__file__).with_name("reviewed.json").read_text())


def fixed(asm):
    # emul is unsigned. Correct its high word only when a sign bit is set.
    for i in (0, 1):
        a, b = f"g{i}", f"g{1 - i}"
        old = f"shri 31,{a},r14\nand {b},r14,r14\nsubo r14,r13,r13"
        label = f"LFixedMul_b0_sign{i}"
        require(asm.count(old) == 1, old)
        asm = asm.replace(old, f"bbc 31,{a},{label}\nsubo {b},r13,r13\n{label}:")
    return asm


def column(asm):
    # In wrapping loops, project the unsigned induction variable onto its
    # low 23 bits and left-justify them. Addition commutes with truncation.
    wrap, post = asm.split("Ldoom_column_c_b16:\n")
    wrap = wrap.replace("ldconst 0x7f,r14\n", "").replace(
        "Ldoom_column_c_b1:\n", "Ldoom_column_c_b1:\nshlo 9,r4,r4\nshlo 9,g3,g3\n"
    )
    wrap, n = re.subn(r"shri 16,(\w+),(\w+)\nand r14,\2,\2", r"shro 25,\1,\2", wrap)
    require(n == 18, "wrapping indices")

    # length > 0 here, so min(index,length-1) has the sign of index.
    # Both selects can update index in place. The other temporary is dead.
    def clamp(m):
        idx, high, _, low = m.groups()
        return (
            f"cmpibl {idx},g0,{high}\nmov g4,{idx}\n{high}:\n"
            f"cmpible 0,{idx},{low}\nmov 0,{idx}\n{low}:\n"
        )

    post, n = re.subn(
        r"cmpibge (\w+),g0,(\w+)\nmov \1,(\w+)\nb \2_done\n\2:\nmov g4,\3\n\2_done:\n"
        r"cmpibg 0,\1,(\w+)\nmov \3,\1\nb \4_done\n\4:\nmov 0,\1\n\4_done:\n",
        clamp,
        post,
    )
    require(n == 18, "clamped indices")
    return wrap + "Ldoom_column_c_b16:\n" + post


def fill(asm):
    # A byte splat into four consecutive local registers. Peel to a
    # 16-byte boundary before issuing stq, then reuse the scalar cleanup.
    label = "Ldoom_nl_memset_b"
    head, rest = asm.split(label + "4:\n")
    loop, tail = rest.split(label + "5:\n")
    require(
        loop.startswith("".join(f"stob g1,{i or ''}(g2)\n" for i in range(8))),
        "fill loop",
    )
    # At b4 g2 is the current destination, g3 the remaining byte count,
    # g0 the original return value. Short fills retain the old 8-byte loop.
    code = [
        f"cmpobg 16,g3,{label}4",
        "ldconst 0xff,r4",
        "and r4,g1,r4",
        "ldconst 0x1010101,r5",
        "mulo r4,r5,r4",
        "mov r4,r5",
        "movl r4,r6",
        f"{label}4_align:",
        "and 15,g2,g4",
        f"cmpobe 0,g4,{label}4_aligned",
        "stob g1,(g2)",
        "addo 1,g2,g2",
        "subo 1,g3,g3",
        f"b {label}4_align",
        f"{label}4_aligned:",
        "ldconst 64,g4",
        f"cmpobg g4,g3,{label}4_small",
        f"{label}4_bulk:",
        "stq r4,(g2)",
        "stq r4,16(g2)",
        "stq r4,32(g2)",
        "stq r4,48(g2)",
        "addo g4,g2,g2",
        "subo g4,g3,g3",
        f"cmpoble g4,g3,{label}4_bulk",
        f"{label}4_small:",
        f"cmpobg 16,g3,{label}5",
        f"{label}4_wide:",
        "stq r4,(g2)",
        "addo 16,g2,g2",
        "subo 16,g3,g3",
        f"cmpoble 16,g3,{label}4_wide",
        f"cmpobg 8,g3,{label}5",
    ]
    return head + "\n".join(code) + "\n" + label + "4:\n" + loop + label + "5:\n" + tail


def copy(asm):
    # The source and destination are disjoint, and 64000 is a multiple
    # of 128. Keep the byte and word fallback for misaligned screens.
    label = "Ldoom_screen_copy_b"
    head, rest = asm.split(label + "10:\n")
    _, tail = rest.split(label + "12:\n")
    head = head.replace("ldconst 0xffffffe0,r9", "ldconst 0xffffff80,r9")
    code = [
        label + "10:",
        "mov r10,g2",
        "or g0,g1,g3",
        "and 15,g3,g3",
        f"cmpobne 0,g3,{label}11",
    ]
    for width, suffix, loop in [(16, "q", label + "10_quad"), (8, "l", label + "11")]:
        code.append(loop + ":")
        for i in range(0, 128, width):
            code.extend(
                [f"ld{suffix} {i or ''}(g1),r12", f"st{suffix} r12,{i or ''}(g0)"]
            )
        code.extend(
            [
                "lda 128(g0),g0",
                "lda 128(g1),g1",
                "addo r9,g2,g2",
                f"cmpobne 0,g2,{loop}",
            ]
        )
        if width == 16:
            code.append("ret")
    return head + "\n".join(code) + "\n" + label + "12:\n" + tail


def spans(asm):
    # Four bytes per low-detail pair makes the alignment test invariant.
    # Unswitch it once. Clone the existing pair kernel, retaining its
    # load/store order, with a two-sample tail before the odd sample.
    label = "Ldoom_span_b"
    head, rest = asm.split(label + "3:\n")
    single, rest = rest.split(label + "4:\n")
    low, tail = rest.split(label + "9:\n")
    samples, stores = low.split("and 3,g0,r5\n")
    samples = samples.split(label + "5:\n")[1]
    unaligned = stores.split(label + "6:\n")[1].split("b " + label + "8\n")[0]
    aligned = stores.split(label + "7:\n")[1].split(label + "8:\n")[0]

    def groups(block, core, stride):
        out = [
            f"{label}{block}:",
            f"cmpobg 8,g5,{label}{block}_tail",
            f"{label}{block}_bulk:",
        ]
        for i in range(4):

            def offset(m):
                disp = int(m[1] or "0") + stride * i
                return f",{disp or ''}(g0)"

            out.extend(
                [re.sub(r",(\d*)\(g0\)", offset, core).rstrip(), "addo g4,g7,g3"]
            )
        out.extend(
            [
                f"addo {stride * 4},g0,g0",
                "subo 8,g5,g5",
                f"cmpoble 8,g5,{label}{block}_bulk",
                f"cmpobg 2,g5,{label}9",
                f"{label}{block}_tail:",
                core.rstrip(),
                f"addo {stride},g0,g0",
                "addo g4,g7,g3",
                "subo 2,g5,g5",
                f"cmpoble 2,g5,{label}{block}_tail",
                f"b {label}9",
            ]
        )
        return "\n".join(out) + "\n"

    return (
        head
        + groups(3, single.split("addo 2,g0,g0")[0], 2)
        + label
        + "4:\nand 3,g0,r5\ncmpobe 0,r5,"
        + label
        + "7\n"
        + groups(6, samples + unaligned, 4)
        + groups(7, samples + aligned, 4)
        + label
        + "9:\n"
        + tail
    )


def walls(asm):
    # In the pinned engine neither texture lookup nor the column callbacks
    # write rw_x, rw_stopx or any of the three interpolation steps.
    # Keep stores of rw_x visible to callees at the original boundary.
    require(not re.search(r"\br(?:3|8|12|13|14)\b", asm), "wall locals busy")
    asm = asm.replace(
        "ld _rw_x,g0\nld _rw_stopx,g1\ncmpibge g0,g1,",
        "ld _rw_x,r8\nld _rw_stopx,r3\ncmpibge r8,r3,",
    )
    setup = ""
    for i, name in enumerate(("rw_scalestep", "topstep", "bottomstep"), 12):
        setup += f"ld _{name},r{i}\n"
        asm = asm.replace(f"ld _{name},g1\naddo g1,g0,g0", f"addo r{i},g0,g0")
    asm = asm.replace("LR_RenderSegLoop_b1:\n", "LR_RenderSegLoop_b1:\n" + setup)
    asm = asm.replace(
        "ld _rw_x,g0\naddo 1,g0,g0\nst g0,_rw_x\nld _rw_stopx,g1\ncmpibl g0,g1,",
        "addo 1,r8,r8\nst r8,_rw_x\ncmpibl r8,r3,",
    )
    for plane, arg in (("ceiling", "g2"), ("floor", "g1")):
        asm = asm.replace(f"ld _{plane}plane,g0\n", "").replace(
            f"stob {arg},343(g0)", f"stob {arg},343(g3)"
        )
    asm = re.sub(r"ld _rw_x,g[012]\n", "", asm)
    asm = re.sub(r"\[g[012]\*([12])\]", r"[r8*\1]", asm)
    return asm.replace("_xtoviewangle[g1*4]", "_xtoviewangle[r8*4]").replace(
        "st g1,_dc_x", "st r8,_dc_x"
    )


passes = dict(
    doom_column_c=column,
    doom_nl_memset=fill,
    doom_span=spans,
    doom_screen_copy=copy,
    R_RenderSegLoop=walls,
    FixedMul=fixed,
)


def lower(name, data):
    require(name in passes and hashlib.sha256(data).hexdigest() == reviewed[name], name)
    return passes[name](data.decode())


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = root / "six"
    for name in passes:
        source = name + (".ir.s" if name == "R_RenderSegLoop" else ".s")
        (out / (name + ".six.s")).write_text(lower(name, (root / source).read_bytes()))
    data = bytearray((root / "full.base").read_bytes())
    require(hashlib.sha256(data).hexdigest() == reviewed["full.base"], "base")
    (out / "named").write_bytes(thinker(tails(data)))
