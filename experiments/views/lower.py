"""Late i960 schedules for the reviewed v20 renderer and its direct callees."""

import json
import re
import sys
from pathlib import Path

from experiments.six.record import sha
from validate import require


def spans(s):
    """Identical boundaries neither emit spans nor update spanstart."""
    s = s.replace("mov g0,r4\nmov g1,r5\nmov g2,r6\nmov g3,r7", "movq g0,r4")
    s = s.replace(
        "movq g0,r4",
        """cmpobne g1,g3,LR_MakeSpans_b0_work
cmpobe g2,g4,LR_MakeSpans_b20
LR_MakeSpans_b0_work:
movq g0,r4""",
    )
    return s


def masked(s):
    """The v20 column callbacks preserve sprite scale, clips and post data."""
    head = s.split("LR_DrawMaskedColumn_b1:")[0]
    s = (
        head
        + """ld _sprtopscreen,r6
ld _spryscale,r7
ld _dc_x,g3
ld _mfloorclip,g1
ldis (g1)[g3*2],r8
subo 1,r8,r8
ld _mceilingclip,g1
ldis (g1)[g3*2],r9
addo 1,r9,r9
LR_DrawMaskedColumn_b2:
mulo g2,r7,g1
addo r6,g1,g1
ldob 1(r4),r13
addo r10,g1,g3
shri 16,g3,g3
mulo r13,r7,g0
addo g0,g1,g0
subo 1,g0,g0
shri 16,g0,g0
cmpible g0,r8,LR_DrawMaskedColumn_b4
mov r8,g0
LR_DrawMaskedColumn_b4:
st g0,_dc_yh
cmpibge g3,r9,LR_DrawMaskedColumn_b6
mov r9,g3
LR_DrawMaskedColumn_b6:
st g3,_dc_yl
cmpibg g3,g0,LR_DrawMaskedColumn_b9
cmpobe 0,r13,LR_DrawMaskedColumn_b9
addo 3,r4,g0
st g0,_dc_source
shlo 16,g2,g0
subo g0,r5,g0
st g0,_dc_texturemid
st r13,_dc_postlength
ld _colfunc,g0
callx (g0)
mov 0,r12
st r12,_dc_postlength
LR_DrawMaskedColumn_b9:
lda 4(r4)[r13*1],r4
ldob (r4),g2
cmpobne g2,r11,LR_DrawMaskedColumn_b2
LR_DrawMaskedColumn_b10:
st r5,_dc_texturemid
ret
"""
    )
    return s


def lumps(s):
    """Inline valid Z_ChangeTag2 hits. Keep error reporting and allocation calls."""
    s = s.replace(
        "LW_CacheLumpNum_b5:\n",
        """LW_CacheLumpNum_b5:
ld -12(r7),g2
ldconst 0x1d4a11,g3
cmpobne g2,g3,LW_CacheLumpNum_b5_checked
cmpibg 7,r5,LW_CacheLumpNum_b5_publish
ld -20(r7),g2
cmpobe 0,g2,LW_CacheLumpNum_b5_checked
LW_CacheLumpNum_b5_publish:
st r5,-16(r7)
mov r7,g0
ret
LW_CacheLumpNum_b5_checked:
""",
    )

    s = s.replace("addo r9,r8,g0\n", "").replace("addo 20,g0,r6\n", "")
    s = s.replace("LW_CacheLumpNum_b4:\n", "LW_CacheLumpNum_b4:\nlda 20(r8)[r9*1],r6\n")
    return s


def columns(s):
    """Use scaled indexing and terminate the two bulk loops by end pointer."""
    s = s.replace(
        "mov g1,g2\nld _ylookup[g2*4],g0\nshlo 1,g3,g1\nld _columnofs[g1*4],g6\nld _columnofs+4[g1*4],g7",
        "ld _ylookup[g1*4],g0\nld _columnofs[g3*8],g6\nld _columnofs+4[g3*8],g7",
    )
    s = s.replace("subo g0,g2,g2", "subo g0,g1,g2")
    s = s.replace("shro 16,r4,r8\ncmpobge r8,g0,LR_DrawColumnLow_b5_pair_old\n", "")
    # The checked last index dominates the first. Even before checking
    # the last sign bit, INT_MAX + 199 * 0x7fffff fits unsigned 32 bits.
    s = s.replace("ldconst 320,r11\nmulo r11,r9,r8", "mulo r14,r9,r8")
    s = s.replace("ldconst 0x140,r11", "ldconst 0x140,r14").replace(
        "cmpobge g3,r11", "cmpobge g3,r14"
    )
    s = s.replace("ldconst 320,r14\nlda -3840", "lda -3840")
    s = s.replace(
        """mulo r14,r9,r8
subo r8,g6,g6
addo r9,g5,g5
mulo 20,r9,r9""",
        """mulo r14,g5,r11
addo g6,r11,r11
mulo r14,r9,r8
subo r8,g6,g6
mulo 20,r9,r9""",
    )
    for loop in ("normal", "post"):
        a = "LR_DrawColumnLow_b5_pair_" + loop + "_loop"
        s = s.replace("subo 8,g5,g5\ncmpobne 0,g5," + a, "cmpobne g6,r11," + a)
    return s


def angles(s):
    """Fold ordinal den < 512 into (den >> 8) < 2, retaining the clamp."""

    def slope(m):
        num, den = ("g1", "g0") if m[1] else ("g0", "g1")
        label = f"LR_PointToAngle_b0_inline{m.start()}"
        return f"""shro 8,{den},g2
ldconst 2048,r11
cmpobg 2,g2,{label}_max
shlo 3,{num},g0
divo g2,g0,g0
cmpoble g0,r11,{label}_done
{label}_max:
mov r11,g0
{label}_done:"""

    s, n = re.subn(r"(mov g0,r12\nmov g1,g0\nmov r12,g1\n)?callx _SlopeDiv", slope, s)
    require(n == 8, "SlopeDiv sites")
    return s


def textures(s):
    """Reload composite data only after generation."""
    s = s.replace(
        "cmpobne 0,g0,LR_GetColumn_b3", "cmpobne 0,g0,LR_GetColumn_b3_hit"
    ).replace("ld (g0)[r4*4],g0\naddo", "ld (g0)[r4*4],g0\nLR_GetColumn_b3_hit:\naddo")
    return s


def segments(s):
    """Carry wall fractions through v20 callbacks and reuse clipping loads."""
    s = s.replace("ldconst 0x2f,r10\n", "").replace("mov r10,g1", "ldconst 47,g1")
    s = s.replace("ld _topfrac,g1\nlda 4095(g1),g1", "lda 4095(r15),g1").replace(
        "ld _bottomfrac,g0\nshri 12,g0,r5", "shri 12,r10,r5"
    )
    s = s.replace(
        "LR_RenderSegLoop_b2:\n",
        "ld _topfrac,r15\nld _bottomfrac,r10\nLR_RenderSegLoop_b2:\n",
    )
    s = s.replace(
        "ld _topfrac,g0\naddo r13,g0,g0\nst g0,_topfrac",
        "addo r13,r15,r15\nst r15,_topfrac",
    ).replace(
        "ld _bottomfrac,g0\naddo r14,g0,g0\nst g0,_bottomfrac",
        "addo r14,r10,r10\nst r10,_bottomfrac",
    )
    s = s.replace(
        "addo 1,g1,g1\ncmpibge r6,g1",
        "addo 1,g1,g1\nldis _floorclip[r8*2],g4\ncmpibge r6,g1",
    )
    s = s.replace("ldis _floorclip[r8*2],g3\ncmpibl g2,g3", "cmpibl g2,g4").replace(
        "subo 1,g3,g2", "subo 1,g4,g2"
    )
    s = s.replace("ldis _floorclip[r8*2],g1\ncmpibl r5,g1", "cmpibl r5,g4").replace(
        "subo 1,g1,r5", "subo 1,g4,r5"
    )
    s = (
        s.replace(
            "subo 1,g1,g1\nldis _ceilingclip[r8*2],g3\ncmpibg g2,g3",
            "subo 1,g4,g4\ncmpibge g2,g1",
        )
        .replace("addo 1,g3,g2", "mov g1,g2")
        .replace("cmpibg g2,g1,LR_RenderSegLoop_b8", "cmpibg g2,g4,LR_RenderSegLoop_b8")
        .replace("stob g1,343", "stob g4,343")
    )
    s = s.replace(
        "ld _markceiling,g2\ncmpobe 0,g2", "ld _markceiling,g6\ncmpobe 0,g6", 1
    ).replace("ld _markfloor,g2\ncmpobe 0,g2", "ld _markfloor,g7\ncmpobe 0,g7", 1)

    s = (
        s.replace("ldconst 0x30,r11", "ld _rw_scale,r11")
        .replace("ld _rw_scale,g0\nshri 12,g0,g1", "shri 12,r11,g1\nldconst 48,g0")
        .replace("cmpobl g1,r11", "cmpobl g1,g0")
        .replace("divo g0,r9,g0", "divo r11,r9,g0")
        .replace(
            "ld _rw_scale,g0\naddo r12,g0,g0\nst g0,_rw_scale",
            "addo r12,r11,r11\nst r11,_rw_scale",
        )
    )

    # Guard all texture flags once before selecting the call-free loop.
    # Only this loop may delay publishing the accumulators until exit.
    a = s.index("LR_RenderSegLoop_b2:")
    flat = (
        s[a : s.index("ld _segtextured,g0")]
        .replace("ld _markfloor,g7\n", "")
        .replace("ld _markceiling,g6\n", "")
    )
    flat += """LR_RenderSegLoop_b9:
cmpobe 0,g6,LR_RenderSegLoop_b9_floor
subo 1,r6,g1
stos g1,_ceilingclip[r8*2]
LR_RenderSegLoop_b9_floor:
cmpobe 0,g7,LR_RenderSegLoop_b27
addo 1,r5,g1
stos g1,_floorclip[r8*2]
"""
    flat = flat.replace("LR_RenderSegLoop_", "LR_RenderSegLoop_b0_flat_")
    s = (
        s[:a]
        + """ld _segtextured,g0
cmpobne 0,g0,LR_RenderSegLoop_b2
ld _maskedtexture,g0
cmpobne 0,g0,LR_RenderSegLoop_b2
ld _midtexture,g0
cmpobne 0,g0,LR_RenderSegLoop_b2
ld _toptexture,g0
cmpobne 0,g0,LR_RenderSegLoop_b2
ld _bottomtexture,g0
cmpobne 0,g0,LR_RenderSegLoop_b2
ld _markceiling,g6
ld _markfloor,g7
"""
        + flat
        + """LR_RenderSegLoop_b0_flat_b27:
addo r12,r11,r11
addo r13,r15,r15
addo r14,r10,r10
addo 1,r8,r8
cmpibl r8,r3,LR_RenderSegLoop_b0_flat_b2
st r11,_rw_scale
st r15,_topfrac
st r10,_bottomfrac
st r8,_rw_x
ret
"""
        + s[a:]
    )
    return s


passes = {
    "R_MakeSpans.ir.s": spans,
    "R_DrawMaskedColumn.ir.s": masked,
    "cross/R_RenderSegLoop.cross.s": segments,
    "pairs/R_DrawColumnLow.pair.s": columns,
    "next/W_CacheLumpNum.ir.s": lumps,
    "next/R_PointToAngle.four.s": angles,
    "next/R_GetColumn.ir.s": textures,
}
# Inlining requires these exact callees. The baseline image pins the
# indirect callback implementations and global layouts used by this study.
dependencies = ("next/SlopeDiv.ir.s", "next/Z_ChangeTag2.ir.s", "pairs/pairs.o")


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for path in (*passes, *dependencies):
        require(sha(root / path) == pins[path], path)
    return {
        Path(path).name.split(".")[0]: fn((root / path).read_text())
        for path, fn in passes.items()
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, asm in generate(root).items():
        (root / "views" / (name + ".view.s")).write_text(asm)
