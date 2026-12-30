"""Checked late i960 passes for the Swift + JT linked benchmark."""

import hashlib
import json
from pathlib import Path
import sys


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"unexpected assembly around {old[:48]}")
    return s.replace(old, new)


def region(s, a, b, new):
    start = s.index(a)
    return s[:start] + new + s[s.index(b, start + len(a)) :]


def queue(seg, col):
    # The 16-byte aligned record survives R_GetColumn in locals. Publish
    # the globals before the callback and reload the source from its result.
    seg = region(
        seg,
        "Lframe_flush:",
        "lda 32(r5),r5",
        """Lframe_flush:
ldq (r5),r8
ldq 16(r5),r12
st r10,_dc_x
st r11,_dc_yl
st r12,_dc_yh
st r13,_dc_iscale
st r14,_dc_texturemid
st r15,_dc_colormap
movl r8,g0
callx _R_GetColumn
st g0,_dc_source
movl r10,g2
movq r12,g4
callx _ir_queued
""",
    )
    # Only the existing fixed viewport mode queues these columns.
    col += """
.align 4
.globl _ir_queued
_ir_queued:
subo g3,g4,r4
cmpibg 0,r4,Lqueue_done
ld _ir_wallbase,r10
cmpobe 0,r10,Lqueue_old
subo r10,g7,r11
ldconst 7936,r8
cmpobg r11,r8,Lqueue_old
ldconst 168,r8
cmpobge g4,r8,Lqueue_old
bbs 31,g3,Lqueue_old
ld _ylookup[g3*4],r9
ld _centery,r8
subo r8,g3,r8
mulo g5,r8,r8
mov g5,g3
addo 1,r4,g5
addo g6,r8,r4
lda (r9)[g2*2],g6
mov g0,g1
ldconst 320,r14
b LR_DrawColumnLow_b5_pair_ready
Lqueue_done:
ret
Lqueue_old:
bx _R_DrawColumnLow
"""
    return seg, col


def wall(seg):
    # Resolve loop-invariant flat-plane flags once. Each one-sided loop
    # updates all running wall coordinates even when a column is clipped.
    seg = flat(seg)
    # Keep g1 as the final texture column, r4 is only needed across
    # top/bottom calls in two-tier segments.
    seg = once(
        seg,
        "shri 16,g0,r4\nshri 12,r11,g1\ncmpoble g1,r7,Lopaque_select696\nmov r7,g1\nLopaque_select696:\nld (g12)[g1*4],g6",
        "shri 16,g0,g1\nshri 12,r11,g0\ncmpoble g0,r7,Lopaque_select696\nmov r7,g0\nLopaque_select696:\nld (g12)[g0*4],g6",
    )
    seg = once(
        seg,
        "mov g8,g0\nmov r4,g1\nmov r8,g2\nmov r6,g3\nmov r5,g4\nld _rw_midtexturemid,g5",
        "mov g8,g0\nmov r8,g2\nmov r6,g3\nmov r5,g4\nld _rw_midtexturemid,g5",
    )
    return once(seg, ".space 5008\n", "")


def columns(col):
    # Enter the vertical strip at the required height. Anchor at the
    # exclusive end so neither an end-pointer comparison nor a loop
    # backedge is necessary. Empty columns are rejected by the caller.
    for stem, table, lit in [
        ("Llit", "Llit_sizes", True),
        (
            "LR_DrawColumnLow_b5_pair_normal",
            "LR_DrawColumnLow_b5_pair_normal_sizes",
            False,
        ),
    ]:
        loop = stem + "_loop"
        a = col.index(table + ":")
        b = col.index("\nret\n", col.index(loop + ":", a)) + 5
        code = (
            table
            + ":\n"
            + "".join(f".long {320 * (n - 200)},{loop}_{200 - n}\n" for n in range(201))
        )
        for i in range(200):
            code += f"{loop}_{i}:\nshro 25,r4,r8\n"
            if not lit:
                code += "ldob (g1)[r8*1],r8\n"
            code += "ldos (g1)[r8*2],r8\n" if lit else "ldos (g2)[r8*2],r8\n"
            if i < 199:
                code += "addo g3,r4,r4\n"
            code += f"stos r8,{320 * i}(g6)\n"
        col = col[:a] + code + loop + "_200:\nret\n" + col[b:]
        col = col.replace(
            "ldq " + table + "[g5*16],r8\naddo g6,r10,r11", "ldl " + table + "[g5*8],r8"
        )
    # A validated post with unit stride has a contiguous source. The
    # low sixteen fractional bits cannot affect any source index.
    unit = """Lunit:
shro 16,r4,r8
addo g1,r8,g1
.globl _ir_unit
_ir_unit:
ldl Lunit_size[g5*8],r8
addo r8,g6,g6
addo g5,g1,g1
bx (r9)
.align 3
Lunit_size:
"""
    for n in range(201):
        unit += f".long {320 * (n - 200)},Lunit_{n}\n"
    for n in range(200, 0, -1):
        unit += f"Lunit_{n}:\nldob -{n}(g1),r8\nldos (g2)[r8*2],r8\nstos r8,{320 * (200 - n)}(g6)\n"
    unit += "Lunit_0:\nret\n"
    col = region(col, "Lunit:", ".align 4\n.globl _ir_tier", unit)
    col = once(col, ".space 6352\n", "")
    return once(
        col,
        "addo 1,g5,g5\nmov g7,r11",
        "b Lchecked_start\n.globl _ir_checked\n_ir_checked:\nmov g4,r4\nLchecked_start:\naddo 1,g5,g5\nmov g7,r11",
    )


def masked(s):
    # Compare both endpoints once, including for large posts. Reuse
    # the private post renderer with the validated length. Preserve
    # texturemid (g0) until both slow-path branches have been excluded.
    s = region(
        s,
        "cmpoble 16,g5,Lpost_call",
        "Lmask_next:",
        """bbs 31,g4,Lpost_call
mulo r12,g5,g2
addo g4,g2,g2
shro 16,g2,g2
cmpobge g2,r13,Lpost_call
cmpobe r12,r10,Lmask_unit
cmpoble 16,g5,Lmask_large
lda _ir_pair_maps[r14*2],g2
ldl Lpost_len[g5*8],g0
addo g6,g0,g6
lda 3(r4),g0
bx (g1)
Lmask_large:
mov r12,g3
mov r14,g7
callx _ir_checked
b Lmask_next
Lmask_unit:
ldconst 200,g2
cmpobge g5,g2,Lpost_call
shro 16,g4,g2
addo g2,g1,g1
lda _ir_pair_maps[r14*2],g2
addo 1,g5,g5
callx _ir_unit
b Lmask_next
Lpost_call:
mov r12,g3
mov r13,g2
mov r14,g7
callx _ir_clipped
""",
    )
    s = once(s, "addo r12,g4,g4\nb Lmask_next", "b Lmask_next")
    return once(s, ".space 2800\n", "")


def flat(s):
    mark = "LR_RenderSegLoop_b0_flat_b27"
    for name in ["floor", "ceiling"]:
        label = "Lonly_" + name
        a = s.index(label + ":")
        b = s.index("b " + mark, a)
        body = s[a:b].replace(mark, label + "_advance")
        body = body.replace("cmpobe 0,g7," + label + "_advance\n", "")
        body = body.replace("ld _" + name + "plane,g3\n", "")
        update = s[s.index(mark + ":") : s.index("ret\n", s.index(mark + ":")) + 4]
        update = update.replace(mark, label + "_advance").replace(
            "LR_RenderSegLoop_b0_flat_b2", label
        )
        s = (
            s[:a]
            + label
            + "_start:\nld _"
            + name
            + "plane,g3\n"
            + body
            + update
            + s[b + len("b " + mark) + 1 :]
        )
    return once(
        s,
        """LR_RenderSegLoop_b0_flat_b2:
cmpobe 0,g6,Lonly_floor
cmpobe 0,g7,Lonly_ceiling""",
        """or g6,g7,g0
cmpobe 0,g0,Lflat_empty
cmpobe 0,g6,Lonly_floor_start
cmpobe 0,g7,Lonly_ceiling_start
LR_RenderSegLoop_b0_flat_b2:""",
    ).replace(
        "LR_RenderSegLoop_b2:\nlda 4095(r15),g1",
        """Lflat_empty:
subo r8,r3,g0
mulo g0,r12,g1
addo g1,r11,r11
mulo g0,r13,g1
addo g1,r15,r15
mulo g0,r14,g1
addo g1,r10,r10
st r11,_rw_scale
st r15,_topfrac
st r10,_bottomfrac
st r3,_rw_x
ret
LR_RenderSegLoop_b2:
lda 4095(r15),g1""",
    )


def project(p):
    # Use the product's high word directly while the low word is dead.
    p = once(
        p,
        "mov g3,r12\nst r12,_cachedxstep[r4*4]\nst r13,_cachedystep[r4*4]\nshlo 10,r12,g4",
        "st g3,_cachedxstep[r4*4]\nst r13,_cachedystep[r4*4]\nshlo 10,g3,g4",
    )
    return once(p, ".space 3872\n", "")


def spans(p, span):
    # g0 already points 320 bytes before the exclusive end. The
    # vertical strip uses the same fixed right edge as the general strip.
    p = region(
        p,
        "lda 320(g0),g0\nshlo 1,g5,r8\nsubo r8,g0,g0\nshro 26,g3,r8",
        "Lvertical_width:",
        """shro 26,g3,r8
lda (g1)[r8*2],g1
ldl Lvertical_width[g5*8],r12
bx (r12)
.align 3
""",
    )
    p = p[: p.index("Lvertical_width:")] + "Lvertical_width:\n"
    p += "".join(f".long Lvertical_loop+{16 * (160 - w)},64512\n" for w in range(161))
    p += "Lvertical_loop:\n"
    for n in range(160):
        p += f"and r13,g3,r5\nldos (g1)[r5*2],r5\naddo g4,g3,g3\nstos r5,{n * 2}(g0)\n"
    p += "ret\n"
    p = region(
        p,
        "Lrow_plain:",
        "Lrow_b7:",
        """Lrow_plain:
ld _ir_flat_palette,r11
subo r11,g2,r11
lda _ir_pair_maps[r11*2],g2
mov g9,g1
bx _ir_row_plain
""",
    )
    span = once(span, ".space 4448\n", "")
    span += """
.align 4
.globl _ir_row_plain
_ir_row_plain:
ldconst 4032,r14
ld Lplain_size[g5*4],r8
bx (r8)
Lplain_size:
"""
    for n in range(161):
        span += f".long Lplain_{n}\n"
    for n in range(160, 0, -1):
        span += f"""Lplain_{n}:
shro 4,g3,r4
shro 26,g3,r5
modify r14,r4,r5
ldob (g1)[r5*1],r5
ldos (g2)[r5*2],r5
addo g4,g3,g3
stos r5,{320 - 2 * n}(g0)
"""
    span += "Lplain_0:\nret\n"
    return p, span


def generate(src, out):
    inputs = json.loads(Path(__file__).with_name("inputs.json").read_text())
    asm = {}
    for rel, digest in inputs.items():
        data = (src / rel).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"unreviewed input {rel}")
        asm[Path(rel).name.split(".")[0]] = data.decode()
    s, c = queue(asm["R_RenderSegLoop"], asm["R_DrawColumnLow"])
    s = wall(s)
    asm["R_RenderSegLoop"] = s
    asm["R_DrawColumnLow"] = columns(c)
    asm["R_DrawMaskedColumn"] = masked(asm["R_DrawMaskedColumn"])
    p = project(asm["R_MapPlane"])
    asm["R_MapPlane"], asm["R_DrawSpanLow"] = spans(p, asm["R_DrawSpanLow"])
    for k, data in asm.items():
        (out / (k + ".s")).write_text(data)


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
