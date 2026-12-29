"""Private projection, clipping and wall lowerings on the compact image."""

import sys
from pathlib import Path
from experiments.six.record import sha
from experiments.jt.compact.lower import generate
from experiments.jt.sprint.lower import once, region
from experiments.jt.next.loops import lower
from jt_next import strength, forward
from experiments.jt.next.hot import edges, find, segments, sprite


def wall(s):
    # Reuse both scale factors and the center across all four heights.
    # Combine the sign fixups of the two products with the same height.
    def pair(src, y, base, step):
        return f"""emul {src},r8,g2
emul {src},r15,g4
bbc 31,{src},L{y}_pos
subo r8,g3,g3
subo r15,g5,g5
L{y}_pos:
bbc 31,r8,L{y}_scale
subo {src},g3,g3
L{y}_scale:
bbc 31,r15,L{y}_step
subo {src},g5,g5
L{y}_step:
shlo 16,g3,g3
shro 16,g2,g2
or g2,g3,g2
subo g2,r5,g2
st g2,_{base}
shlo 16,g5,g5
shro 16,g4,g4
or g4,g5,g4
subo g4,0,g4
st g4,_{step}
"""

    s = region(
        s,
        "LR_StoreWallRange_b67:",
        "LR_StoreWallRange_b72:",
        """LR_StoreWallRange_b67:
ld _worldtop,r6
ld _worldbottom,r7
ld _rw_scale,r8
ld _rw_scalestep,r15
ld _centeryfrac,r5
shri 4,r5,r5
shri 4,r6,r6
shri 4,r7,r7
st r6,_worldtop
st r7,_worldbottom
"""
        + pair("r6", "top", "topfrac", "topstep")
        + pair("r7", "bottom", "bottomfrac", "bottomstep")
        + """ld _backsector,g0
cmpobe 0,g0,LR_StoreWallRange_b72
ld _worldhigh,g0
ld _worldlow,g1
shri 4,g0,g0
shri 4,g1,g1
st g0,_worldhigh
st g1,_worldlow
cmpibge g0,r6,Llow_test
"""
        + pair("g0", "high", "pixhigh", "pixhighstep")
        + """Llow_test:
cmpible g1,r7,LR_StoreWallRange_b72
"""
        + pair("g1", "low", "pixlow", "pixlowstep"),
    )
    # Carry range arguments in locals across the two CheckPlane calls.
    s = once(
        s,
        "LR_StoreWallRange_b72:",
        "LR_StoreWallRange_b72:\nld _rw_stopx,r8\nsubo 1,r8,r8",
    )
    s = s.replace(
        "ld _rw_x,g1\nld _rw_stopx,g2\nsubo 1,g2,g2\ncallx _R_CheckPlane",
        "mov r4,g1\nmov r8,g2\ncallx _R_CheckPlane",
    )
    return "\n".join(forward(strength(s.splitlines()))) + "\n"


def planes(s):
    # With a 664-byte stride only one of the two starts is 16-byte aligned.
    # Peel or finish with a doubleword, keeping both sentinel bytes intact.
    start = s.index("lda 24(g0),g3\nlda 312(g0),g4")
    s = (
        s[:start]
        + """movl r4,r6
lda 24(g0),g3
bbc 3,g3,Lplane_aligned
stl r4,(g3)
addo 8,g3,g3
Lplane_aligned:
"""
        + "".join(f"stq r4,{16 * i}(g3)\n" for i in range(19))
        + """bbc 3,g0,Lplane_tail
stl r4,328(g0)
Lplane_tail:
st r4,336(g0)
stob r4,340(g0)
ret
"""
    )
    return s + lower()


def project(s):
    # The only packed projection calls are inside the private sweep.
    # Fuse the start coordinate load into the callee and shorten the
    # critical register chain leading to the computed span entry.
    s = once(
        s, "_ir_project:\nmovl g0,r4", "_ir_project:\nmov g0,r4\nld _spanstart[g0*4],r5"
    )
    # Keep row in g0 until the framebuffer address has been formed.
    # Only the cold ray builder needs to spill it into a local.
    a, b = s.index("_ir_project:"), s.index("Lrow_fill:")
    core = s[a:b].replace("mov g0,r4\n", "").replace("[r4*", "[g0*")
    s = s[:a] + core + s[b:]
    s = once(s, "Lray_miss:\n", "Lray_miss:\nmov g0,r4\n")
    s = once(s, "b Lray_hit", "mov r4,g0\nb Lray_hit")
    s = once(s, "b Lrow_light", "mov r4,g0\nb Lrow_light")
    return s


def run(d, x, mode=Path("next"), *, lit_rows=52, raw_rows=44):
    if str(mode) not in ("next", "full"):
        raise ValueError(mode)
    full = str(mode) == "full"
    generate(d, x)
    src = d / "swift/R_StoreWallRange.swift.s"
    assert (
        sha(src) == "71cafd350f1f38f37804928bf2ab28d1dd7199c75e477adbe5396f74cc526b42"
    )
    w = wall(src.read_text())
    for reg in () if full else ("r4", "r5"):
        w = once(
            w,
            f"ld _viewangle,g0\nld _xtoviewangle[{reg}*4],g1\naddo g1,g0,g0\ncallx _R_ScaleFromGlobalAngle",
            f"ld _xtoviewangle[{reg}*4],g0\ncallx _next_scale",
        )
    (x / "R_StoreWallRange.s").write_text(w)
    p = x / "R_DrawPlanes.s"
    s = planes(p.read_text())
    for reg in ("r5", "r6"):
        s = once(
            s,
            f"ld _spanstart[{reg}*4],g1\nmov {reg},g0\ncallx _ir_project",
            f"mov {reg},g0\ncallx _ir_project",
        )
    p.write_text(find(edges(s)))
    p = x / "R_RenderSegLoop.s"
    z = segments(p.read_text())
    if not full:
        z = once(
            z,
            "_R_ScaleFromGlobalAngle:",
            """_R_ScaleFromGlobalAngle:
ld _viewangle,g5
subo g5,g0,g0
.globl _next_scale
_next_scale:""",
        )
        z = region(
            z,
            "subo g4,g0,g4\nsubo g5,g0,g5",
            "shro 19,g5,g5",
            """lda 1073741824(g0),g0
subo g4,g5,g4
addo g4,g0,g4
""",
        ).replace("shro 19,g5,g5\nshro 19,g4,g4", "shro 19,g0,g5\nshro 19,g4,g4")
    p.write_text(z)
    p = x / "R_DrawMaskedColumn.s"
    p.write_text(sprite(p.read_text()))
    p = x / "R_MapPlane.s"
    z = project(p.read_text())
    table = "Lwidth:\n"
    for i in range(161):
        table += f".long 0,_ir_bulk+{20 * (160 - i)},64512,1\n"
    s = region(z, "Lwidth:", "Lray_miss:", table)
    s = s.replace(
        "ldq Lwidth[g5*16],r12\naddo r12,g0,g0\nbx (r13)",
        "ldq Lwidth[g5*16],r12\nbx (r13)",
    )
    p.write_text(s)
    p = x / "R_DrawSpanLow.s"
    s = p.read_text().split("_ir_bulk:\n")[0] + "_ir_bulk:\n"
    # All 160 span entries share a return. Each row skips a prefix
    # of 20-byte groups. Only the very last group can shrink.
    for i in range(160):
        s += "shro 26,g3,r5\nmodify r14,g3,r5\nldos (g1)[r5*2],r5\n"
        if full or i != 159:
            s += "addo g4,g3,g3\n"
        s += f"stos r5,{i * 2}(g0)\n"
    p.write_text(s + "ret\n")
    if full:
        return full_height(x)
    p = x / "R_DrawColumnLow.s"
    s = p.read_text()
    for stem, lit, width in [
        ("Llit", True, lit_rows),
        ("LR_DrawColumnLow_b5_pair_normal", False, raw_rows),
    ]:
        table = stem + "_sizes"
        loop = stem + "_loop"
        a = s.index(table + ":")
        b = s.index("ret\n", a)
        t = table + ":\n"
        for k in range(201):
            off = (-k) % width
            t += f".long {-320 * off},{loop}_{off},{(k + off) // width - 1},0\n"
        for k in range(width):
            t += f"{loop}_{k}:\nshro 25,r4,r8\n"
            if not lit:
                t += "ldob (g1)[r8*1],r8\n"
            t += f"ldos (g{1 if lit else 2})[r8*2],r8\n"
            if k < width - 1:
                t += "addo g3,r4,r4\n"
            t += f"stos r8,{320 * k}(g6)\n"
        t += f"cmpobe 0,r10,{loop}_done\naddo g3,r4,r4\nsubo 1,r10,r10\nlda {320 * width}(g6),g6\nb {loop}_0\n{loop}_done:\n"
        s = s[:a] + t + s[b:]
        s = s.replace(
            "ldq " + table + "[g5*16],r8\naddo r10,g6,r10",
            "ldq " + table + "[g5*16],r8",
        )
    # The private column calls already carry height minus one in r3.
    # Fold the +1 into the lookup displacement.
    i = s.index("Ltier_lit:")
    j = s.index("Ltier_raw:", i)
    body = (
        s[i:j]
        .replace("addo 1,r3,g5\n", "")
        .replace("_sizes[g5*16]", "_sizes+16[r3*16]")
    )
    s = s[:i] + body + s[j:]
    p.write_text(s)


def full_height(x):
    """Comparison only. Reproduce the 200-row wall experiment."""
    p = x / "R_DrawColumnLow.s"
    s = p.read_text()
    for stem, lit in [("Llit", True), ("LR_DrawColumnLow_b5_pair_normal", False)]:
        table = stem + "_sizes"
        loop = stem + "_loop"
        a = s.index(table + ":")
        b = s.index("ret\n", a)
        t = table + ":\n"
        for k in range(201):
            t += f".long {-320 * (200 - k)},{loop}_{k}\n"
        for k in range(200, 0, -1):
            t += f"{loop}_{k}:\nshro 25,r4,r8\n"
            if not lit:
                t += "ldob (g1)[r8*1],r8\n"
            t += f"ldos (g{1 if lit else 2})[r8*2],r8\n"
            if k > 1:
                t += "addo g3,r4,r4\n"
            t += f"stos r8,{320 * (200 - k)}(g6)\n"
        s = s[:a] + t + loop + "_0:\n" + s[b:]
        s = s.replace(
            "ldq " + table + "[g5*16],r8\naddo r10,g6,r10", "ldl " + table + "[g5*8],r8"
        )
    p.write_text(s)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
