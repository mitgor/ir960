"""Opt-in late passes over exact i960 schedules from the previous study."""

import hashlib
import json
import re
import sys
from pathlib import Path

from validate import require

sources = {
    "doom_nl_memcpy": "doom_nl_memcpy.s",
    "R_DrawColumnLow": "R_DrawColumnLow.ir.s",
    "doom_column_c": "six/doom_column_c.six.s",
    "FixedMul": "six/FixedMul.six.s",
    "R_MapPlane": "R_MapPlane.ir.s",
    "R_PointOnSide": "R_PointOnSide.s",
    "AM_clipMline": "AM_clipMline.ir.s",
    "R_RenderSegLoop": "six/R_RenderSegLoop.six.s",
    "R_StoreWallRange": "next/R_StoreWallRange.four.s",
    "R_DrawSpanLow": "R_DrawSpanLow.ir.s",
    "doom_span": "six/doom_span.six.s",
    "AM_drawWalls": "AM_drawWalls.ir.s",
    "V_DrawPatch": "V_DrawPatch.ir.s",
}
calls = {
    "R_MapPlane": 6,
    "AM_clipMline": 4,
    "R_PointOnSide": 2,
    "R_RenderSegLoop": 1,
    "R_StoreWallRange": 10,
}


def copy_loop(asm):
    # Disjoint, ordinary memory. Preserve g0 for the return. Select the
    # widest jointly aligned transfer and never read beyond the count.
    label = "Ldoom_nl_memcpy_b"
    head, rest = asm.split("ldconst 0xffffffff,r14\n")
    byte = rest.split(label + "4:\n")[1].split(label + "5:\n")[0]
    code = [
        label + "0:",
        "mov g0,g3",
        f"cmpobg 4,g2,{label}5",
        "or g0,g1,g4",
        "and 3,g4,g5",
        f"cmpobne 0,g5,{label}4",
        f"cmpobg 8,g2,{label}3",
        "and 7,g4,g5",
        f"cmpobne 0,g5,{label}3",
        f"cmpobg 16,g2,{label}2",
        "and 15,g4,g5",
        f"cmpobne 0,g5,{label}2",
    ]
    for block, size, suffix in [(1, 16, "q"), (2, 8, "l"), (3, 4, "")]:
        if block > 1:
            code.append(f"cmpobg {size},g2,{label}{block}_done")
        code.extend(
            [
                f"{label}{block}:",
                f"ld{suffix} (g1),r12",
                f"st{suffix} r12,(g3)",
                f"addo {size},g1,g1",
                f"addo {size},g3,g3",
                f"subo {size},g2,g2",
                f"cmpoble {size},g2,{label}{block}",
                f"{label}{block}_done:",
            ]
        )
    code.extend(
        [
            f"b {label}5",
            label + "4:",
            byte.rstrip(),
            label + "5:",
            f"cmpobe 0,g2,{label}7",
            label + "6:",
            "ldob (g1),g4",
            "stob g4,(g3)",
            "addo 1,g1,g1",
            "addo 1,g3,g3",
            "subo 1,g2,g2",
            f"cmpobne 0,g2,{label}6",
            label + "7:",
            "ret",
        ]
    )
    return head + "\n".join(code) + "\n"


def fuse_column(caller, callee):
    # Scalar replacement of the eight-field stack-only job. Reuse the
    # callee's register layout at its first branch, including nullable dst2.
    head, rest = caller.split("LR_DrawColumnLow_b5:\n")
    tail = rest.split("LR_DrawColumnLow_b6:\n")[1]
    require(len(re.findall(r"^st \w+,\d+\(fp\)$", rest, re.M)) == 8, "job stores")
    head = head.replace("lda 64(sp),sp\n", "")
    body = callee.split("ld 28(g0),g0\n")[1].replace(
        "Ldoom_column_c_", "LR_DrawColumnLow_b5_"
    )
    setup = """LR_DrawColumnLow_b5:
ld _dc_x,g1
ld _dc_yl,g2
ld _ylookup[g2*4],g0
shlo 1,g1,g1
ld _columnofs[g1*4],g6
ld _columnofs+4[g1*4],g7
addo g0,g6,g6
addo g0,g7,g7
addo 1,r4,g5
ld _dc_iscale,g3
ld _centery,g0
subo g0,g2,g2
mulo g3,g2,g2
ld _dc_texturemid,r4
addo g2,r4,r4
ld _dc_source,g1
ld _dc_colormap,g2
ld _dc_postlength,g0
ldconst 0xffffffff,r13
"""
    return head + setup + body.rstrip() + "\nLR_DrawColumnLow_b6:\n" + tail


def inline_mul(name, asm, callee):
    # A call may clobber g2:g3. Use that pair for emul to leave the
    # caller's local window intact, including loop invariants in r12:r13.
    block = callee.split("LFixedMul_b0:\n")[1].split("\nret")[0]
    block = block.replace("r12", "g2").replace("r13", "g3")
    if name == "R_PointOnSide":
        # The multiply commutes, so the first argument swap is redundant.
        asm = asm.replace("mov g0,r15\nmov g1,g0\nmov r15,g1\n", "")
    pieces = asm.split("callx _FixedMul")
    require(len(pieces) == calls[name] + 1, name)
    output = pieces[0]
    for i, rest in enumerate(pieces[1:]):
        body = block.replace("LFixedMul_b0", f"L{name}_b0_mul{i}")
        if rest.startswith("\nshri 16,g0,g0\n"):
            # Arithmetic shift discards the low product half. Sign extend
            # bits 32..47, preserving 32-bit wrap of the fixed-point result.
            body = body.split("shlo 16,g3,g3")[0] + "shlo 16,g3,g0"
        output += body + rest
    return output


def span_index(asm):
    # After shro 26 the result occupies bits 0..5 only. Insert bits
    # 6..11 directly from the other coordinate with the existing mask.
    asm, n = re.subn(
        r"shro 26,(\w+),(\w+)\nand r14,(\w+),\3\nor \3,\2,\2",
        r"shro 26,\1,\2\nmodify r14,\3,\2",
        asm,
    )
    require(n == 31, "span samples")
    return asm


def specialize_span(caller, callee):
    # Only the low-detail wrapper fixes g6 to one. Keep the general
    # function available for other users, and keep both alignment paths.
    head, tail = caller.split("mov 1,g6\nbx _doom_span\n")
    init = callee.split("_doom_span:\n")[1].split("Ldoom_span_b0:")[0]
    body = "Ldoom_span_b4:\n" + callee.split("Ldoom_span_b4:\n")[1]
    body = body.replace("cmpobne 0,g6,Ldoom_span_b11\nb Ldoom_span_b12\n", "")
    body = body.replace("Ldoom_span_", "LR_DrawSpanLow_b5_")
    return head + init + "cmpobg 2,g5,LR_DrawSpanLow_b5_b9\n" + body + tail


def automap(asm):
    # Private static line coordinates are only read by AM_drawMline.
    # Materialize at the common call site, and on the last skipped edge
    # to preserve the final contents. The called renderer does not
    # change the line array, cheat flag or line count.
    label = "LAM_drawWalls_b"
    head, rest = asm.split(label + "1:\n")
    coords = rest.split("shlo 6,r4,g1\n")[1].split("ld _cheating,g2\n")[0]
    coords = coords.replace("(g0)[g1*1]", "(r4)")
    decisions = rest.split("ld _cheating,g2\n")[1].split(label + "23:\n")[0]
    decisions = decisions.replace("(g0)[g1*1]", "(r4)").replace("0,g2,", "0,r6,")
    decisions = decisions.replace(label + "23", label + "23_skip")
    decisions, n = re.subn(
        r"lda _l\.11,g0\n((?:mov r\d+,g1\n)?)callx _AM_drawMline\n(?:b LAM_drawWalls_b23_skip\n)?",
        r"\1b LAM_drawWalls_b23_draw\n",
        decisions,
    )
    require(n == 8, "automap calls")
    # Identical solid-wall colour on either cheat edge.
    before, after = decisions.split(label + "18:\n")
    decisions = (
        before.replace(label + "18\n", label + "22\n")
        + label
        + "21:"
        + after.split(label + "21:")[1]
    )
    decisions = decisions.removesuffix("b " + label + "23_draw\n")
    return f"""{head}{label}1:
mov g0,r5
ld _lines,r4
ld _cheating,r6
{label}2:
{decisions}{label}23_draw:
{coords}lda _l.11,g0
callx _AM_drawMline
b {label}23_next
{label}23_skip:
cmpobne 1,r5,{label}23_next
{coords}{label}23_next:
lda 64(r4),r4
subo 1,r5,r5
cmpobne 0,r5,{label}2
{label}24:
ret
"""


def patch(asm):
    # The byte pointer advances exactly length times, even for empty
    # posts. The next header is one byte after it. Avoid a length reload.
    label = "LV_DrawPatch_b"
    head, rest = asm.split("subo 1,g5,r5\n", 1)
    head = head.replace("ldconst 0xffffffff,r8\n", "")
    tail = rest.split(label + "19:\n")[1].split(label + "18_taken:")[0]
    data = rest.split("LV_DrawPatch_str42:\n")[1]
    code = [f"cmpobe 0,g5,{label}18"]
    for width in (8, 4, 2):
        next_block = width // 2
        code.extend(
            [f"{label}12_{width}:", f"cmpobg {width},g5,{label}12_{next_block}"]
        )
        for i in range(width):
            code.extend([f"ldob {i or ''}(g7),r5", f"stob r5,{320 * i or ''}(g6)"])
        code.extend(
            [f"addo {width},g7,g7", f"lda {320 * width}(g6),g6", f"subo {width},g5,g5"]
        )
        if width == 8:
            code.append(f"cmpoble 8,g5,{label}12_8")
    code.extend(
        [
            f"{label}12_1:",
            f"cmpobe 0,g5,{label}18",
            "ldob (g7),r5",
            "stob r5,(g6)",
            "addo 1,g7,g7",
            f"{label}18:",
            "addo 1,g7,g4",
            "ldob 1(g7),g5",
            f"cmpobne g5,r9,{label}11",
            f"{label}19:",
            tail.rstrip(),
            "LV_DrawPatch_str42:",
            data.rstrip(),
        ]
    )
    return head + "\n".join(code) + "\n"


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    asm = {}
    for name, file in sources.items():
        data = (root / file).read_bytes()
        require(hashlib.sha256(data).hexdigest() == pins[name], name)
        asm[name] = data.decode()
    span = span_index(asm["doom_span"])
    return {
        "doom_nl_memcpy": copy_loop(asm["doom_nl_memcpy"]),
        "R_DrawColumnLow": fuse_column(asm["R_DrawColumnLow"], asm["doom_column_c"]),
        **{name: inline_mul(name, asm[name], asm["FixedMul"]) for name in calls},
        "doom_span": span,
        "R_DrawSpanLow": specialize_span(asm["R_DrawSpanLow"], span),
        "AM_drawWalls": automap(asm["AM_drawWalls"]),
        "V_DrawPatch": patch(asm["V_DrawPatch"]),
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, text in generate(root).items():
        (root / "cross" / (name + ".cross.s")).write_text(text)
