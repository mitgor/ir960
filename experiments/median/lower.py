"""Private low-detail calling conventions for the reviewed v20 renderer."""

import json
import sys
from pathlib import Path

from experiments.six.record import sha
from validate import require


def planes(s, edges):
    # The private sweep inherits the original sentinel writes. Only enter
    # after checking the low-detail layout and live paired palette.
    gate = """ld _spanfunc,g1
lda _R_DrawSpanLow,g2
cmpobne g1,g2,Lmedian_generic
ld _fixedcolormap,g1
cmpobne 0,g1,Lmedian_generic
ld _viewwidth,g1
ldconst 160,g2
cmpobne g1,g2,Lmedian_generic
cmpobge r5,g2,Lmedian_generic
cmpobg r7,g2,Lmedian_generic
ld _viewheight,g1
ldconst 168,g2
cmpobne g1,g2,Lmedian_generic
ld _viewwindowx,g1
cmpobne 0,g1,Lmedian_generic
ld _ylookup,g1
bbs 0,g1,Lmedian_generic
ld _ir_pair_base,g1
cmpobe 0,g1,Lmedian_generic
ld _colormaps,g2
cmpobne g1,g2,Lmedian_generic
ld _planeheight,g2
bbs 31,g2,Lmedian_generic
mov r6,g0
mov r5,g3
mov r7,g4
callx Lmedian_sweep
b LR_DrawPlanes_b13
Lmedian_generic:
"""
    s = s.replace("LR_DrawPlanes_b11:\n", "LR_DrawPlanes_b11:\n" + gate)
    # Fuse the edge walker and MakeSpans. r5/r6 are modified by the
    # close loops, r7/r8 by the open loops. Reload all four on advance.
    body = edges[edges.index("LR_MakeSpans_b0:") : edges.index("LR_MakeSpans_b20:")]
    body = body.replace("LR_MakeSpans_", "Ledge_").replace(
        "callx _R_MapPlane", "callx _ir_project"
    )
    return (
        s
        + """.text
.align 4
Lmedian_sweep:
movq g8,r12
mov g12,r11
mov g0,r3
mov g3,r4
mov g4,r10
mov g2,g8
ld _ds_source,g9
ld _planezlight,g10
lda _ir_pair_maps,g11
shlo 1,g1,g1
subo g1,g11,g11
ldconst 65535,g12
ld _viewx,g6
ld _viewy,g7
subo g7,0,g7
Ledge_next:
ldob 20(r3)[r4*1],r5
ldob 21(r3)[r4*1],r7
ldob 342(r3)[r4*1],r6
ldob 343(r3)[r4*1],r8
cmpobne r5,r7,Ledge_b0
cmpobe r6,r8,Ledge_b20
"""
        + body
        + """Ledge_b20:
addo 1,r4,r4
cmpoble r4,r10,Ledge_next
movq r12,g8
mov r11,g12
ret
"""
    )


def project(s):
    # Retain the original caches, signed projection and rounding. The
    # private client never observes the intermediate ds_* scratch slots.
    body = s[s.index("LR_MapPlane_b5:") : s.index("ld _fixedcolormap")]
    miss = s[s.index("LR_MapPlane_b7:") : s.index("LR_MapPlane_b10:")]
    body += (
        """shri 20,r7,g0
ldconst 127,r11
cmpoble g0,r11,Lrow_light
mov r11,g0
Lrow_light:
ld (g10)[g0*4],g2
lda (g11)[g2*2],g2
shlo 10,r14,g3
shri 6,r15,g1
modify g12,g1,g3
shlo 10,r12,g4
shri 6,r13,g1
modify g12,g1,g4
ld _ylookup[r4*4],g0
lda (g0)[r5*2],g0
mov g9,g1
subo r5,r6,g5
addo 1,g5,g5
bx LR_DrawSpanLow_b5_lit
"""
        + miss
    )
    body = "".join(line for line in body.splitlines(True) if "_ds_" not in line)
    for old, new in [
        ("ld _planeheight,g0\n", ""),
        ("cmpobne g0,g1,", "cmpobne g8,g1,"),
        ("st g0,_cachedheight", "st g8,_cachedheight"),
        ("emul g0,g1,g2", "emul g8,g1,g2"),
        ("ld _viewx,r9\n", ""),
        ("addo g0,r9,r14", "addo g0,g6,r14"),
        ("ld _viewy,r9\n", ""),
        ("subo r9,0,g1\nsubo g0,g1,r15", "subo g0,g7,r15"),
    ]:
        body = body.replace(old, new)
    # The pinned viewport uses positive yslope and distscale. The gate
    # excludes INT_MIN for abs(height). All other sign repairs stay live.
    for i, reg in [(0, "g1"), (3, "g0"), (3, "g1")]:
        start = body.index(f"bbc 31,{reg},LR_MapPlane_b0_mul{i}_")
        body = body[:start] + body[body.index(":\n", start) + 2 :]
    return (
        s
        + """.align 4
.globl _ir_project
_ir_project:
movt g0,r4
"""
        + body.replace("LR_MapPlane_", "Lrow_")
    )


def spans(s):
    # The private client passes the already expanded zlight address.
    return s.replace(
        "lda _ir_pair_maps[r11*2],g2\n",
        """lda _ir_pair_maps[r11*2],g2
.globl LR_DrawSpanLow_b5_lit
LR_DrawSpanLow_b5_lit:
""",
    )


def lookup(s):
    # Inline W_CacheLumpNum's positive texture lump hit with tag PU_CACHE.
    # Preserve the cold, invalid, and allocator diagnostic paths.
    return s.replace(
        "LR_GetColumn_b4:\n",
        """LR_GetColumn_b4:
ld _numlumps,g1
cmpobge g0,g1,Ltexture_slow
ld _lumpinfo,g1
mulo 28,g0,g2
lda (g1)[g2*1],g1
ld 8(g1),g2
ld 4(g2),g2
cmpobne 0,g2,Ltexture_mapped
ld 20(g1),g1
cmpobe 0,g1,Ltexture_slow
ld -12(g1),g2
ldconst 0x1d4a11,g3
cmpobne g2,g3,Ltexture_slow
ld -20(g1),g2
cmpobe 0,g2,Ltexture_slow
mov 8,g2
st g2,-16(g1)
addo r5,g1,g0
ret
Ltexture_mapped:
ld 12(g1),g1
addo g1,g2,g0
addo r5,g0,g0
ret
Ltexture_slow:
""",
    )


def segments(s):
    # Frame setup already validates the viewport, callbacks and post mode.
    s = s.replace(
        "Lframe_begin:\n",
        """Lframe_begin:
mov 0,g0
st g0,_ir_wallbase
""",
    ).replace(
        "st g1,_ir_seen\nlda _ir_camera",
        """st g1,_ir_seen
ld _ir_pair_base,g0
ld _colormaps,g1
cmpobne g0,g1,Lwall_unready
st g0,_ir_wallbase
Lwall_unready:
lda _ir_camera""",
    )
    for i in range(3):
        s = s.replace(
            f"ld _colfunc,g0\ncallx (g0)\nLframe_done{i}:",
            f"""ld _ir_wallbase,g1
cmpobe 0,g1,Lwall_generic{i}
callx _ir_wallcolumn
Lframe_done{i}:""",
        )
        s += f"""Lwall_generic{i}:
ld _colfunc,g0
callx (g0)
b Lframe_done{i}
"""
    return s + ".comm _ir_wallbase,4,2\n"


def columns(s):
    # Contiguous pairs at x*2. Preserve empty intervals and fall back for
    # nonstandard lighting or invalid clipping coordinates.
    return (
        s
        + """.align 4
.globl _ir_wallcolumn
_ir_wallcolumn:
ld _dc_yh,g2
ld _dc_yl,g3
subo g3,g2,g5
cmpibg 0,g5,Lwall_empty
ldconst 200,r10
cmpobge g2,r10,_R_DrawColumnLow
bbs 31,g3,_R_DrawColumnLow
ld _dc_colormap,g2
subo g1,g2,r11
ldconst 7936,r10
cmpobg r11,r10,_R_DrawColumnLow
ld _dc_x,g2
ldconst 320,r14
cmpobge g2,r14,_R_DrawColumnLow
ld _ylookup[g3*4],g6
lda (g6)[g2*2],g6
mov g0,g1
ld _centery,g0
subo g0,g3,g2
ld _dc_iscale,g3
mulo g3,g2,g2
ld _dc_texturemid,r4
addo g2,r4,r4
addo 1,g5,g5
b LR_DrawColumnLow_b5_pair_ready
Lwall_empty:
ret
"""
    )


passes = {
    "frames/R_DrawPlanes.frame.s": planes,
    "pairs/R_MapPlane.pair.s": project,
    "frames/R_DrawSpanLow.frame.s": spans,
    "views/R_GetColumn.view.s": lookup,
    "frames/R_RenderSegLoop.frame.s": segments,
    "frames/R_DrawColumnLow.frame.s": columns,
}
edges = "views/R_MakeSpans.view.s"
inputs = [*passes, edges, "frames/frames.o", "views/W_CacheLumpNum.view.s"]


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for path in inputs:
        require(sha(root / path) == pins[path], path)
    result = {}
    for path, fn in passes.items():
        name = Path(path).name.split(".")[0]
        source = (root / path).read_text()
        result[name] = (
            planes(source, (root / edges).read_text()) if fn is planes else fn(source)
        )
        require(result[name] != source, f"unchanged schedule for {name}")
    return result


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "median" / (name + ".median.s")).write_text(code)
