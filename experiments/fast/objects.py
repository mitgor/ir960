"""Private clipping paths for the reviewed v20 renderer."""


def index(s):
    # DrawPlanes runs after BSP construction and before the masked pass.
    # Build ordered lists only when enough sprites will amortize the scan.
    return (
        s.replace("_R_DrawPlanes:\n", "_R_DrawPlanes:\ncallx Lbins_make\n")
        + """.text
.align 4
Lbins_make:
mov 0,g0
st g0,_ir_bins_end
ld _vissprite_p,g0
lda _vissprites+480,g1
cmpobl g0,g1,Lbins_skip
ld _ds_p,r4
lda _drawsegs,r5
lda 768(r5),g0
cmpobl r4,g0,Lbins_skip
lda 12288(r5),g0
cmpobg r4,g0,Lbins_skip
lda _ir_bins,g0
lda _ir_bins+1028,g1
lda _ir_bins+2056,g2
lda _ir_bins+3084,g3
lda _ir_bins+4112,g4
stq g0,_ir_tails
st g4,_ir_tails+16
st r4,_ir_bins_end
ldconst 160,r10
Lbins_scan:
lda -48(r4),r4
ld 24(r4),g0
cmpobne 0,g0,Lbins_range
ld 44(r4),g0
cmpobe 0,g0,Lbins_next
Lbins_range:
ld 4(r4),g0
ld 8(r4),g1
cmpobge g1,r10,Lbins_abort
cmpobg g0,g1,Lbins_abort
shro 5,g0,g0
shro 5,g1,g1
Lbins_add:
ld _ir_tails[g0*4],g2
st r4,(g2)
addo 4,g2,g2
st g2,_ir_tails[g0*4]
addo 1,g0,g0
cmpoble g0,g1,Lbins_add
Lbins_next:
cmpobg r4,r5,Lbins_scan
mov 0,g5
ldq _ir_tails,g0
ld _ir_tails+16,g4
st g5,(g0)
st g5,(g1)
st g5,(g2)
st g5,(g3)
st g5,(g4)
Lbins_skip:
ret
Lbins_abort:
mov 0,g0
st g0,_ir_bins_end
ret
.comm _ir_bins_end,4,2
.comm _ir_bins,5140,4
.comm _ir_tails,20,4
"""
    )


def sprites(s):
    # Multi-bin sprites keep the full reverse traversal to avoid duplicates.
    a = s.index("LR_DrawSprite_b5:")
    b = s.index("LR_DrawSprite_b66:")
    body = s[a:b].replace("LR_DrawSprite_", "Lbin_")
    body = body[: body.index("Lbin_b7:")] + body[body.index("Lbin_b9:") :]
    return (
        s.replace(
            "ld _ds_p,g0\n",
            """ld _ds_p,g0
ld _ir_bins_end,g1
cmpobne g0,g1,Lsprite_all
cmpobe 0,g1,Lsprite_all
shro 5,r5,g1
shro 5,r6,g2
cmpobne g1,g2,Lsprite_all
cmpoble 5,g1,Lsprite_all
ldconst 1028,g0
mulo g1,g0,g0
lda _ir_bins[g0*1],r15
b Lbin_b66
Lsprite_all:
""",
        )
        + body
        + """Lbin_b66:
ld (r15),r7
addo 4,r15,r15
cmpobne 0,r7,Lbin_b5
b LR_DrawSprite_b67
"""
    )


def walls(s):
    # Midtextures mark a solid wall. Only use the direct loop when drawing
    # immediately with the standard paired callback. The wrapper saves g8:12.
    p = "LR_RenderSegLoop_"
    start = s.index(p + "b2:\n")
    body = s[start : s.index(p + "b8:\n", start)]
    body += s[s.index(p + "b10:\n") : s.index(p + "b11:\n")]
    body += s[s.index(p + "b26:\n") : s.index(p + "b28:\n")]
    for old, new in [
        ("ld _rw_centerangle,g0\n", ""),
        ("addo g1,g0,g0", "addo g1,g9,g0"),
        ("ld _rw_offset,r4\n", ""),
        ("subo g0,r4,g0", "subo g0,g10,g0"),
        ("ld _rw_distance,g1\nemul g0,g1,g2", "emul g0,g11,g2"),
        ("subo g1,g3,g3", "subo g11,g3,g3"),
        ("bbc 31,g1,", "bbc 31,g11,"),
        ("ld _walllights,g2\nld (g2)[g1*4],g1", "ld (g12)[g1*4],g1"),
        ("ld _rw_midtexturemid,g1\nst g1,_dc_texturemid", "mov g8,g0"),
        ("ld _ir_mode,g2\ncmpobne 0,g2,Lframe_special2\n", ""),
        ("cmpobe 0,g1,Lwall_generic2\n", ""),
        ("Lframe_done2:\n", ""),
    ]:
        body = body.replace(old, new)
    body = body.replace(p, "Lsolid_").replace("Lsolid_b8", "Lsolid_b10")
    return (
        s.replace(
            "Lframe_ready:\n",
            """Lframe_ready:
ld _midtexture,g0
cmpobe 0,g0,Lwall_full
ld _ir_wallbase,g1
cmpobe 0,g1,Lwall_full
ld _ir_mode,g1
cmpobne 0,g1,Lwall_full
ld _segtextured,g1
cmpobe 0,g1,Lwall_full
ld _rw_x,g1
ld _rw_stopx,g2
addo 2,g1,g3
cmpibge g3,g2,Lwall_full
movq g8,r12
mov g12,r11
mov g0,g8
ld _rw_centerangle,g9
ld _rw_offset,g10
ld _rw_distance,g11
ld _walllights,g12
ld _rw_midtexturemid,g0
st g0,_dc_texturemid
callx Lsolid_entry
movq r12,g8
mov r11,g12
ret
Lwall_full:
""",
        )
        + """Lsolid_entry:
mov g1,r8
mov g2,r3
ld _rw_scale,r11
ldconst 0xffffffff,r9
ld _rw_scalestep,r12
ld _topstep,r13
ld _bottomstep,r14
ld _topfrac,r15
ld _bottomfrac,r10
"""
        + body
        + "ret\n"
    )


def masked(s):
    return s.replace(
        """addo 3,r4,g0
st g0,_dc_source
shlo 16,g2,g0
subo g0,r5,g0
st g0,_dc_texturemid
st r13,_dc_postlength
ld _colfunc,g0
callx (g0)""",
        """mov g0,g4
addo 3,r4,g1
st g1,_dc_source
shlo 16,g2,g0
subo g0,r5,g0
ld _colfunc,g2
lda _R_DrawColumnLow,g5
cmpobne g2,g5,Lpost_generic
ld _ir_wallbase,g5
cmpobe 0,g5,Lpost_generic
mov r13,g2
callx _ir_post
b LR_DrawMaskedColumn_b9
Lpost_generic:
st g0,_dc_texturemid
st r13,_dc_postlength
callx (g2)""",
    )


def posts(s):
    # Clipping has produced a nonempty interval. Forward both bounds, the
    # source and the adjusted texture origin. The generic path still handles
    # fraction clamping, special maps, bad inputs and callback side effects.
    return (
        s
        + """.align 4
.globl _ir_post
_ir_post:
ldconst 200,r10
cmpobge g4,r10,Lpost_slow
bbs 31,g3,Lpost_slow
ld _dc_x,r8
ldconst 320,r14
cmpobge r8,r14,Lpost_slow
ld _dc_colormap,r9
subo g5,r9,r11
ldconst 7936,r10
cmpobg r11,r10,Lpost_slow
subo g3,g4,g5
ld _ylookup[g3*4],g6
lda (g6)[r8*2],g6
ld _centery,r8
subo r8,g3,r8
ld _dc_iscale,g3
ldconst 0x7fffff,r10
cmpobg g3,r10,Lpost_slow
mulo g3,r8,r4
addo g0,r4,r4
bbs 31,r4,Lpost_slow
mulo g3,g5,r8
addo r4,r8,r8
shro 16,r8,r8
cmpobge r8,g2,Lpost_slow
addo 1,g5,g5
b LR_DrawColumnLow_b5_pair_post_ready
Lpost_slow:
st g0,_dc_texturemid
st g2,_dc_postlength
callx _R_DrawColumnLow
mov 0,g0
st g0,_dc_postlength
ret
"""
    )
