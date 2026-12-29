"""Specializations of the wall range and segment paths in the reviewed engine."""

from experiments.jt.sprint.lower import once


def scale():
    # Keep both sine lookups and all original fixed-point rounding boundaries.
    # An integral projection makes the first multiply exact. When the second
    # sine and distance are nonnegative the high word already has the desired
    # scale after shifting the sine. Negative inputs retain signed helpers.
    return """
.align 4
.globl _R_ScaleFromGlobalAngle
_R_ScaleFromGlobalAngle:
ld _rw_normalangle,g4
ld _viewangle,g5
subo g4,g0,g4
subo g5,g0,g5
lda 1073741824(g5),g5
lda 1073741824(g4),g4
shro 19,g5,g5
shro 19,g4,g4
ld _finesine[g5*4],r5
ld _finesine[g4*4],g1
ld _projection,g0
ld _rw_distance,r4
ld _detailshift,r3
shlo 16,g0,g2
cmpobne 0,g2,Lscale_general
shro 16,r5,g2
cmpobne 0,g2,Lscale_general
bbs 31,r4,Lscale_general
shri 16,g0,g0
mulo g1,g0,g0
shlo r3,g0,r8
shlo 16,r5,r5
emul r4,r5,r6
Lscale_div:
bbs 31,r8,Lscale_signed
shro 14,r8,r5
cmpibge r5,r7,Lscale_max
shlo 16,r8,r4
shro 16,r8,r5
ediv r7,r4,r10
Lscale_clip:
ldconst 4194304,g0
cmpibge r11,g0,Lscale_done
ldconst 256,g0
cmpible r11,g0,Lscale_done
mov r11,g0
Lscale_done:
ret
Lscale_max:
ldconst 4194304,g0
ret
Lscale_general:
callx _FixedMul
shlo r3,g0,r8
mov r4,g0
mov r5,g1
callx _FixedMul
mov g0,r7
b Lscale_div
Lscale_signed:
shri 16,r8,r5
cmpibge r5,r7,Lscale_max
mov r8,g0
mov r7,g1
callx _FixedDiv
mov g0,r11
b Lscale_clip
"""


def segments(s):
    # Specialize the two frequent single-floor cases. No ceiling marking
    # and no upper texture means the top edge never enters the clip arrays.
    s = once(
        s,
        "ld _bottomfrac,r10\nLboth_b2:",
        """ld _bottomfrac,r10
ld _toptexture,g0
cmpobne 0,g0,Lboth_b2
ld _markceiling,g0
cmpobne 0,g0,Lboth_b2
ld _markfloor,g0
cmpobe 0,g0,Lboth_b2
ld _bottomtexture,g8
ld _maskedtexture,g0
cmpobe 0,g8,Lcheck_grate
cmpobne 0,g0,Lboth_b2
ld _pixlow,r7
ld _pixlowstep,r4
b Lfloor_b2
Lcheck_grate:
cmpobe 0,g0,Lboth_b2
ld _maskedtexturecol,r7
b Lgrate_b2
Lboth_b2:""",
    )

    def block(a, b):
        return s[s.index(a + ":") : s.index(b + ":")]

    # Preserve the difference between the projected bottom and the old
    # floor clip until after publishing the plane span.
    pre = """Lboth_b2:
ldis _ceilingclip[r8*2],g1
addo 1,g1,g1
ldis _floorclip[r8*2],g4
"""
    pre += block("Lboth_b5", "Lboth_b10").replace(
        "ld _markfloor,g7\ncmpobe 0,g7,Lboth_b10\n", ""
    )
    angle = block("Lboth_b10", "Lboth_b12")
    coord = angle[: angle.index("shri 16,g0,r4")]
    advance = s[s.index("Lboth_b27:") : s.index("ret\n", s.index("Lboth_b27:")) + 4]
    floor = (
        pre
        + """Lboth_b10:
lda 4095(r7),g2
shri 12,g2,r6
addo r4,r7,r7
cmpibge r6,g1,Lboth_low
mov g1,r6
Lboth_low:
cmpibg r6,r5,Lboth_skip
"""
        + coord[coord.index("\n") + 1 :]
        + """shri 16,g0,g1
shri 12,r11,g0
ldconst 47,g2
cmpoble g0,g2,Lboth_light
mov g2,g0
Lboth_light:
ld (g12)[g0*4],g6
mov g8,g0
mov r8,g2
mov r6,g3
mov r5,g4
ld _rw_bottomtexturemid,g5
divo r11,r9,g7
callx _ir_centered
stos r6,_floorclip[r8*2]
b Lboth_b27
Lboth_skip:
addo 1,r5,g0
stos g0,_floorclip[r8*2]
"""
        + advance.replace("st r11,_rw_scale", "st r7,_pixlow\nst r11,_rw_scale")
    )
    grate = (
        pre
        + coord
        + """shri 16,g0,g1
stos g1,(r7)[r8*2]
addo 1,r5,g0
stos g0,_floorclip[r8*2]
"""
        + advance
    )
    return (
        s.replace(".space 4544\n", "")
        + floor.replace("Lboth", "Lfloor")
        + grate.replace("Lboth", "Lgrate")
        + scale()
    )


def masked_range():
    # Keep the drawseg state across R_GetColumn and the post renderer.
    # Empty slots still advance X and the running scale. Reuse a positive
    # lump base only inside a single low-detail pass. That draw path cannot
    # allocate, evict or retag lumps. Different or composite lumps force a
    # fresh load. Other callbacks always use the full lookup.
    return """
.align 4
.globl _R_RenderMaskedSegRange
_R_RenderMaskedSegRange:
movq g8,r12
mov g12,r11
callx Lrange_begin
movq r12,g8
mov r11,g12
ret
Lrange_begin:
mov g1,r3
mov g2,r4
ld (g0),g1
st g1,_curline
ld 24(g1),g2
st g2,_frontsector
ld 28(g1),g3
st g3,_backsector
ld 16(g1),g4
ldis 12(g4),g5
ld _texturetranslation,g6
ld (g6)[g5*4],r5
ldis 12(g2),g5
shri 4,g5,g5
ld _extralight,g6
addo g6,g5,g5
ld (g1),g6
ld 4(g1),g7
ld 4(g6),r6
ld 4(g7),r7
cmpobe r6,r7,Lrange_horizontal
ld (g6),r6
ld (g7),r7
cmpobne r6,r7,Lrange_light
addo 1,g5,g5
b Lrange_light
Lrange_horizontal:
subo 1,g5,g5
Lrange_light:
cmpible 0,g5,Lrange_positive
mov 0,g5
Lrange_positive:
cmpibge 15,g5,Lrange_level
mov 15,g5
Lrange_level:
lda (g5)[g5*2],g5
shlo 6,g5,g5
lda _scalelight(g5),r6
st r6,_walllights
ld 44(g0),r7
st r7,_maskedtexturecol
ld 20(g0),r8
st r8,_rw_scalestep
ld 4(g0),g5
ld 12(g0),r9
subo g5,r3,g5
mulo g5,r8,g5
addo r9,g5,r9
ld 40(g0),g5
st g5,_mfloorclip
ld 36(g0),g5
st g5,_mceilingclip
ld 20(g1),g5
ldos 16(g5),g5
bbc 4,g5,Lrange_ceiling
ld (g2),r10
ld (g3),g5
cmpibge r10,g5,Lrange_height
mov g5,r10
Lrange_height:
ld _textureheight,g5
ld (g5)[r5*4],g5
addo g5,r10,r10
b Lrange_mid
Lrange_ceiling:
ld 4(g2),r10
ld 4(g3),g5
cmpible r10,g5,Lrange_mid
mov g5,r10
Lrange_mid:
ld _viewz,g5
subo g5,r10,r10
ld 4(g4),g5
addo g5,r10,r10
st r10,_dc_texturemid
ld _fixedcolormap,r11
cmpobe 0,r11,Lrange_setup
st r11,_dc_colormap
Lrange_setup:
ldconst 32767,r12
ldconst 47,r13
ldconst 0xffffffff,r14
ld _centeryfrac,r15
cmpibg r3,r4,Lrange_done
mov 0,g9
ld _colfunc,g0
lda _R_DrawColumnLow,g1
cmpobne g0,g1,Lrange_loop
ld _texturecolumnlump,g0
cmpobe 0,g0,Lrange_loop
ld (g0)[r5*4],g9
cmpobe 0,g9,Lrange_loop
ld _texturewidthmask,g0
ld (g0)[r5*4],g8
ld _texturecolumnofs,g0
ld (g0)[r5*4],g10
mov 0,g11
Lrange_loop:
ldis (r7)[r3*2],g1
cmpobe r12,g1,Lrange_next
st r3,_dc_x
st r9,_spryscale
cmpobne 0,r11,Lrange_fixed
shri 12,r9,g2
cmpoble g2,r13,Lrange_select
mov r13,g2
Lrange_select:
ld (r6)[g2*4],g2
st g2,_dc_colormap
Lrange_fixed:
emul r9,r10,g2
bbc 31,r9,Lrange_a
subo r10,g3,g3
Lrange_a:
bbc 31,r10,Lrange_b
subo r9,g3,g3
Lrange_b:
shlo 16,g3,g3
shro 16,g2,g2
or g2,g3,g3
subo g3,r15,g3
st g3,_sprtopscreen
divo r9,r14,g2
st g2,_dc_iscale
cmpobe 0,g9,Lrange_load
and g8,g1,g2
ldis (g9)[g2*2],g3
cmpibge 0,g3,Lrange_invalidate
cmpobne g3,g11,Lrange_change
ldos (g10)[g2*2],g0
addo g12,g0,g0
b Lrange_draw
Lrange_change:
mov g3,g11
mov r5,g0
callx _R_GetColumn
ldis (r7)[r3*2],g1
and g8,g1,g1
ldos (g10)[g1*2],g1
subo g1,g0,g12
b Lrange_draw
Lrange_invalidate:
mov 0,g11
Lrange_load:
mov r5,g0
callx _R_GetColumn
Lrange_draw:
subo 3,g0,g0
callx _R_DrawMaskedColumn
stos r12,(r7)[r3*2]
Lrange_next:
addo r8,r9,r9
addo 1,r3,r3
cmpible r3,r4,Lrange_loop
Lrange_done:
st r3,_dc_x
st r9,_spryscale
ret
"""
