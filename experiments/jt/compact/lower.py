"""Late lowering for the checked Swift + JT renderer."""

import json
from pathlib import Path
import sys
from experiments.jt.sprint import lower as sprint
from experiments.jt.sprint.lower import once, region
from experiments.six.record import sha
from experiments.jt.compact.walls import segments, masked_range
from experiments.jt.compact.geometry import distance, visplanes


def runs(col):
    # Column dispatchers only enter with 1..200 rows.
    # The unsigned quotient counts additional rows of the current
    # texel. Compare it with the remaining height before indexing.
    # A single table serves both 16.16 posts and 7.25 wrapped walls.
    prefix = "LR_DrawColumnLow_b5_pair"
    body = """mov 16,r6
Lrepeat:
andnot r4,r13,r8
divo g3,r8,r8
shro r6,r4,r5
ldob (g1)[r5*1],r5
ldos (g2)[r5*2],r5
cmpobge r8,g5,Lrepeat_final
ldq Lrepeat_size[r8*16],r8
mulo g3,r8,r12
addo r12,r4,r4
subo r8,g5,g5
addo r10,g6,g6
bx (r11)
Lrepeat_final:
ldl Lrepeat_size-8[g5*16],r10
mov 0,g5
addo r10,g6,g6
bx (r11)
.align 4
Lrepeat_size:
"""
    for n in range(1, 201):
        body += f".long {n},0,{320 * n},Lrepeat_{n}\n"
    for n in range(200, 0, -1):
        body += f"Lrepeat_{n}:\nstos r5,{320 * (12 - n)}(g6)\n"
    body += "cmpobne 0,g5,Lrepeat\nret\n"
    col = region(col, prefix + "_bounded_run:", prefix + "_wrap:", body)
    return region(col, prefix + "_run:", prefix + "_normal:", "mov 25,r6\nb Lrepeat\n")


def strips(col, height=36):
    # A partial first strip is followed by whole strips. r10 holds the
    # exclusive destination end. Table offsets are relative to the first pixel.
    for stem, lit in [("Llit", True), ("LR_DrawColumnLow_b5_pair_normal", False)]:
        table = stem + "_sizes"
        loop = stem + "_loop"
        start = col.index(table + ":")
        end = col.index("ret\n", start) + 4
        code = table + ":\n"
        for n in range(201):
            skip = (-n) % height
            code += f".long {-320 * skip},{loop}_{skip},{320 * n},0\n"
        for i in range(height):
            code += f"{loop}_{i}:\nshro 25,r4,r8\n"
            if not lit:
                code += "ldob (g1)[r8*1],r8\n"
            code += "ldos (g1)[r8*2],r8\n" if lit else "ldos (g2)[r8*2],r8\n"
            code += f"addo g3,r4,r4\nstos r8,{320 * i}(g6)\n"
        code += f"lda {320 * height}(g6),g6\ncmpobne g6,r10,{loop}_0\n\nret\n"
        col = col[:start] + code + col[end:]
        col = col.replace(
            "ldl " + table + "[g5*8],r8", "ldq " + table + "[g5*16],r8\naddo r10,g6,r10"
        )
    # Unit posts do not need a full-height straight-line loop.
    unit = """_ir_unit:
ldq Lunit_size[g5*16],r8
addo g5,g1,r11
addo r8,g6,g6
subo r10,g1,g1
bx (r9)
.align 4
Lunit_size:
"""
    for n in range(201):
        skip = (-n) % 16
        unit += f".long {-320 * skip},Lunit_{skip},{skip},0\n"
    for i in range(16):
        unit += (
            f"Lunit_{i}:\nldob {i}(g1),r8\nldos (g2)[r8*2],r8\nstos r8,{320 * i}(g6)\n"
        )
    unit += "addo 16,g1,g1\nlda 5120(g6),g6\ncmpobne g1,r11,Lunit_0\nret\n"
    return region(col, "_ir_unit:", ".align 4\n.globl _ir_tier", unit)


def mask(s):
    s = once(s, "Lpost_call:", "Lpost_call:\nst r3,_dc_x")
    # Clip only the final hidden post. Intermediate hidden posts
    # need no published endpoints, texture origin or destination.
    s = region(
        s,
        "addo r10,g1,g3\nshri 16,g3,g3",
        "cmpible g4,r8,Lmask_end",
        """mulo r13,r7,g4
addo g4,g1,g4
shri 16,g4,g4
cmpibl g4,r9,Lhidden
addo r10,g1,g3
shri 16,g3,g3
cmpibg g3,r8,Lhidden
Lpublish:
""",
    )
    s = once(
        s,
        "Lmask_old:",
        """Lhidden:
lda 4(r4)[r13*1],r4
ldob (r4),g2
cmpobne g2,r11,Lmask_loop
addo r10,g1,g3
shri 16,g3,g3
cmpible g4,r8,Lhidden_end
mov r8,g4
Lhidden_end:
st g4,_dc_yh
cmpibge g3,r9,Lhidden_start
mov r9,g3
Lhidden_start:
st g3,_dc_yl
st r5,_dc_texturemid
ret
Lmask_old:""",
    )
    # Extra entry with invariants held by the sprite caller.
    return (
        once(
            s,
            "ld _mfloorclip,g1\nldis (g1)[r3*2],r8",
            "Lmask_clip:\nld _mfloorclip,g1\nldis (g1)[r3*2],r8",
        )
        + """
.align 4
Lsprite_column:
ldconst 255,r11
ldob (g0),g2
cmpobe g2,r11,Lsprite_empty
mov g0,r4
mov g1,r3
mov g8,r14
mov g9,r12
mov g10,r5
mov g11,r6
mov g12,r7
b Lmask_clip
Lsprite_empty:
ret
"""
    )


def sprite():
    # Keep palette offset, sampling step, origin, top and vertical scale
    # in g8:g12 for the normal renderer. Reload from globals for translated
    # or fuzzy sprites. An unaligned patch gets byte loads throughout.
    return """
.align 4
.globl _R_DrawVisSprite
_R_DrawVisSprite:
mov g0,r7
ld _firstspritelump,g4
ld 48(r7),g0
mov 8,g1
addo g0,g4,g0
callx _W_CacheLumpNum
mov g0,r5
ld 52(r7),r8
st r8,_dc_colormap
cmpobe 0,r8,Lvis_fuzz
ld 56(r7),g4
ldconst 0xc000000,g6
and g4,g6,g4
cmpobe 0,g4,Lvis_setup
ld _transcolfunc,g5
st g5,_colfunc
ld _translationtables,g5
shri 18,g4,g4
lda -256(g5)[g4*1],g4
st g4,_dc_translation
b Lvis_setup
Lvis_fuzz:
ld _fuzzcolfunc,g4
st g4,_colfunc
Lvis_setup:
ld 40(r7),r9
mov r9,g0
bbc 31,r9,Lvis_pos
subo r9,0,g0
Lvis_pos:
ld _detailshift,g4
shri g4,g0,r10
st r10,_dc_iscale
ld 44(r7),g0
st g0,_dc_texturemid
ld 36(r7),g1
ld 32(r7),r6
st g1,_spryscale
callx _FixedMul
ld _centeryfrac,g4
subo g0,g4,r11
st r11,_sprtopscreen
ld 8(r7),r3
ld 12(r7),r4
st r3,_dc_x
cmpibl r4,r3,Lvis_done
and 3,r5,g0
cmpobne 0,g0,Lvis_bytes
ldis (r5),r12
ld _ir_wall_live,g0
cmpobe 0,g0,Lvis_aligned
ld _colfunc,g1
lda _R_DrawColumnLow,g2
cmpobne g1,g2,Lvis_aligned
subo g0,r8,r8
ldconst 7936,g1
cmpobg r8,g1,Lvis_aligned
ldconst 160,g1
cmpobge r4,g1,Lvis_aligned
bbs 31,r3,Lvis_aligned
ldconst 0x7fffff,g1
cmpobg r10,g1,Lvis_aligned
movq g8,r12
mov g12,r7
mov r8,g8
mov r10,g9
ld _dc_texturemid,g10
mov r11,g11
ld _spryscale,g12
ldis (r5),r8
Lvis_fast:
shri 16,r6,g0
cmpobge g0,r8,Lvis_bad
ld 8(r5)[g0*4],g0
addo r5,g0,g0
mov r3,g1
callx Lsprite_column
addo r9,r6,r6
addo 1,r3,r3
cmpible r3,r4,Lvis_fast
st r3,_dc_x
movq r12,g8
mov r7,g12
b Lvis_done
Lvis_aligned:
shri 16,r6,g0
cmpobge g0,r12,Lvis_bad
ld 8(r5)[g0*4],g0
addo r5,g0,g0
callx _R_DrawMaskedColumn
addo r9,r6,r6
addo 1,r3,r3
st r3,_dc_x
cmpible r3,r4,Lvis_aligned
b Lvis_done
Lvis_bytes:
ldob (r5),r12
ldob 1(r5),g0
shlo 8,g0,g0
or r12,g0,r12
Lvis_byte:
shri 16,r6,g0
cmpobge g0,r12,Lvis_bad
lda 8(r5)[g0*4],g0
ldob (g0),g1
ldob 1(g0),g2
ldob 2(g0),g3
ldob 3(g0),g4
shlo 8,g2,g2
shlo 16,g3,g3
shlo 24,g4,g4
or g1,g2,g0
or g3,g4,g1
or g1,g0,g0
addo r5,g0,g0
callx _R_DrawMaskedColumn
addo r9,r6,r6
addo 1,r3,r3
st r3,_dc_x
cmpible r3,r4,Lvis_byte
Lvis_done:
ld _basecolfunc,g4
st g4,_colfunc
ret
Lvis_bad:
lda Lvis_msg,g0
callx _I_Error
ret
Lvis_msg:
.ascii "R_DrawSpriteRange: bad texturecolumn\\0"
"""


def planes(p, span):
    # Reuse the public loop for cold spans and keep just a 32-pixel
    # vertical residual. The common lit strip shares its own local tail.
    span = span[: span.index(".globl _ir_row_plain")]
    p = once(
        p, "Lrow_plain:", "Lrow_plain:\nlda 320(g0),g0\nshlo 1,g5,r8\nsubo r8,g0,g0"
    )
    p = once(p, "bx _ir_row_plain", "bx _ir_sparse_span")
    p = (
        p[: p.index("ldl Lvertical_width")]
        + """ldq Lvertical_width[g5*16],r12
addo r12,g0,g0
bx (r13)
.align 4
Lvertical_width:
"""
    )
    for n in range(161):
        off = (-n) % 32
        p += f".long {320 - 2 * (n + off)},Lvertical_loop+{16 * off},64512,{(n + off) // 32}\n"
    p += "Lvertical_loop:\n"
    for i in range(32):
        p += f"and r14,g3,r5\nldos (g1)[r5*2],r5\naddo g4,g3,g3\nstos r5,{i * 2}(g0)\n"
    p += "subo 1,r15,r15\nlda 64(g0),g0\ncmpobne 0,r15,Lvertical_loop\nret\n"
    # Each shaded pixel occupies five four-byte instructions. The sweep
    # opens nonempty spans only, so the count starts at one or more.
    width = 48
    table = "Lwidth:\n"
    for n in range(161):
        off = (-n) % width
        table += f".long {320 - 2 * (n + off)},_ir_bulk+{20 * off},64512,{(n + off) // width}\n"
    p = region(p, "Lwidth:", "Lray_miss:", table)
    p = p.replace(
        "ldq Lwidth[g5*16],r12\nbx (r13)",
        "ldq Lwidth[g5*16],r12\naddo r12,g0,g0\nbx (r13)",
    )
    base = span.index("_ir_bulk:")
    cut = span.index(f"stos r5,{2 * (width - 1)}(g0)\n", base)
    span = (
        span[: span.index("\n", cut)]
        + f"\nsubo 1,r15,r15\nlda {2 * width}(g0),g0\ncmpobne 0,r15,_ir_bulk\nret\n"
    )
    return p, span


def generate(src, out):
    inputs = json.loads(Path(__file__).with_name("inputs.json").read_text())
    for name, digest in inputs.items():
        if sha(src / name) != digest:
            raise ValueError(name)
    sprint.generate(src, out)
    m = out / "R_MapPlane.s"
    t = out / "R_DrawSpanLow.s"
    plane, span = planes(m.read_text(), t.read_text())
    m.write_text(plane)
    t.write_text(span)
    for name, fn in {
        "R_DrawColumnLow": lambda s: runs(strips(s)),
        "R_RenderSegLoop": lambda s: segments(s) + distance(),
        "R_DrawPlanes": lambda s: s + visplanes(),
        "R_DrawMaskedColumn": lambda s: mask(s) + sprite() + masked_range(),
    }.items():
        p = out / (name + ".s")
        p.write_text(fn(p.read_text()))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
