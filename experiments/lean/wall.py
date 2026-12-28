"""Specialize the immediate wall path. Deferred work stays in the old ABI."""

TEXELS = 4096  # Number of source columns, each with a 16-byte record.
LIT = 3584
HOT = 640


def segments(s):
    # Enable the cache for one fixed WAD and one palette bank.
    s = s.replace(
        "Lframe_begin:\nmov 0,g0", "Lframe_begin:\nmov 0,g0\nst g0,_ir_wall_live"
    )
    s = s.replace(
        "st g0,_ir_wallbase\nLwall_unready:",
        """st g0,_ir_wallbase
cmpobe 0,g0,Lwall_unready
ld _numtextures,g1
cmpobe 0,g1,Lwall_unready
ldconst 2048,r4
cmpobg g1,r4,Lwall_unready
ld _fixedcolormap,g1
cmpobne 0,g1,Lwall_unready
ld _ir_wall_palette,g1
cmpobe g0,g1,Lwall_active
cmpobne 0,g1,Lwall_unready
st g0,_ir_wall_palette
Lwall_active:
st g0,_ir_wall_live
Lwall_unready:""",
    )
    # g0 texture, g1 column, g2 x, g3 first, g4 last, g5 texturemid,
    # g6 light and g7 increment. The pinned engine supplies clipped bounds,
    # valid texture IDs and one of the 32 standard wall light tables.
    # Extract the common wall arithmetic from the solid loop. Select the
    # specialized kernel once per segment. g8 preserves top-tier lighting.
    solid = s[s.index("Lsolid_entry:") :]
    common = solid[: solid.index("st g1,_dc_colormap")]
    tail = solid[solid.index("Lsolid_b27:") :]
    head = s[s.index("movq g8,r12") : s.index("ld _rw_midtexturemid,g0")]
    s = s.replace(
        "Lframe_ready:\n",
        """Lframe_ready:
ld _ir_wall_live,g0
cmpobe 0,g0,Lregular
ld _ir_mode,g0
cmpobne 0,g0,Lregular
ld _segtextured,g0
cmpobe 0,g0,Lregular
ld _rw_x,g1
ld _rw_stopx,g2
cmpibge g1,g2,Lregular
ld _midtexture,g0
"""
        + head
        + """cmpobe 0,g8,Ldouble
callx Lopaque_entry
b Ltiers_done
Ldouble:
callx Lboth_entry
Ltiers_done:
movq r12,g8
mov r11,g12
ret
Lregular:
""",
    )
    s += (
        common.replace("Lsolid", "Lopaque")
        + """mov g1,g6
divo r11,r9,g7
mov g8,g0
mov r4,g1
mov r8,g2
mov r6,g3
mov r5,g4
ld _rw_midtexturemid,g5
callx _ir_tier
ld _viewheight,g0
stos g0,_ceilingclip[r8*2]
stos r9,_floorclip[r8*2]
"""
        + tail.replace("Lsolid", "Lopaque")
    )
    tiers = s[s.index("LR_RenderSegLoop_b12:") : s.index("LR_RenderSegLoop_b26:")]
    for index, (j, hi, mid) in enumerate([(17, "r7", "top"), (23, "r5", "bottom")]):
        start = tiers.index(f"LR_RenderSegLoop_b{j}:")
        end = tiers.index(f"Lframe_done{index}:", start)
        tiers = (
            tiers[:start]
            + f"""LR_RenderSegLoop_b{j}:
mov r4,g1
mov r8,g2
mov r6,g3
mov {hi},g4
ld _rw_{mid}texturemid,g5
mov g8,g6
divo r11,r9,g7
callx _ir_tier
"""
            + tiers[tiers.index("\n", end) + 1 :]
        )
    s += (
        common.replace("ld (g12)[g1*4],g1", "ld (g12)[g1*4],g8")
        + tiers.replace("LR_RenderSegLoop", "Lsolid")
        + tail
    ).replace("Lsolid", "Lboth")
    # Offline line traces favored shifting the segment loops by 15 sets.
    # Pad the end to retain the set mapping of all subsequent objects.
    s = s.replace(".text\n", ".text\n.space 240\n", 1)
    return (
        s
        + ".align 4\n.space 7952\n.comm _ir_wall_palette,4,2\n.comm _ir_wall_live,4,2\n"
    )


def columns(s):
    # At unit scale the checked post samples consecutive source bytes.
    p = "LR_DrawColumnLow_b5_pair"
    s = s.replace(
        p + "_post_ready:\nlda _ir_pair_maps[r11*2],g2",
        p
        + """_post_ready:
lda _ir_pair_maps[r11*2],g2
ldconst 65536,r8
cmpobe g3,r8,Lunit""",
    )
    s += (
        """
Lunit:
shro 16,r4,r8
addo g1,r8,g1
subo g5,0,r9
and 7,r9,r9
subo r9,g1,g1
mulo g5,r14,r11
addo g6,r11,r11
mulo r9,r14,r8
subo r8,g6,g6
mulo 12,r9,r9
bx Lunit_loop[r9*1]
Lunit_loop:
"""
        + "".join(
            f"""ldob {k}(g1),r8
ldos (g2)[r8*2],r8
stos r8,{320 * k}(g6)
"""
            for k in range(8)
        )
        + """addo 8,g1,g1
lda 2560(g6),g6
cmpobne g6,r11,Lunit_loop
ret
"""
    )
    # Combine the entry PC and destination adjustment in a single load.
    for name in ("_post", "_normal"):
        label = p + name
        pos = s.index("subo g5,0,r9", s.index(label + ":"))
        end = s.index(label + "_loop:", pos)
        table = "".join(
            f".long {-320 * (-i % 16)},{label}_loop_{-i % 16}\n" for i in range(16)
        )
        s = (
            s[:pos]
            + f"""and 15,g5,r9
ldl {label}_loop_entry[r9*8],r8
mulo r14,g5,r11
addo g6,r11,r11
addo r8,g6,g6
bx (r9)
.align 3
{label}_loop_entry:
"""
            + table
            + s[end:]
        )
    # Each lookup record holds a live owner slot, offset, biased pointer
    # to 32 page entries and a reserved word. A zero owner forces resolution
    # through R_GetColumn. A composite has bit 31 set and no zone tag write.
    # Each page entry starts as a sample count and becomes a pointer on fill.
    block = s[s.index(p + "_normal:") : s.index(p + "_post:")]
    block = block.replace(p + "_normal", "Llit").replace(
        "ldob (g1)[r8*1],r8\nldos (g2)[r8*2],r8", "ldos (g1)[r8*2],r8"
    )
    return (
        s
        + f"""
.align 4
.globl _ir_tier
_ir_tier:
subo g3,g4,r3
cmpibg 0,r3,Ltier_empty
ldl _ir_tex[g0*8],r4
cmpobe 0,r5,Ltier_miss
and r4,g1,r4
lda (r5)[r4*16],r15
ldq (r15),r8
cmpobe 0,r8,Ltier_miss
ld (r8),r12
cmpobe 0,r12,Ltier_miss
bbs 31,r9,Ltier_composite
mov 8,r13
st r13,-16(r12)
addo r9,r12,r12
Ltier_src:
ldconst 11264,r4
cmpoble g7,r4,Ltier_raw
cmpobe 0,r10,Ltier_raw
shro 8,g6,r11
ld (r10)[r11*4],g1
ldconst {HOT},r4
cmpoble g1,r4,Ltier_train
Ltier_lit:
ld _ylookup[g3*4],g0
lda (g0)[g2*2],g6
ld _centery,g0
subo g0,g3,g0
mulo g7,g0,g0
addo g0,g5,r4
mov g7,g3
addo 1,r3,g5
ldconst 320,r14
b Llit
Ltier_composite:
clrbit 31,r9,r9
addo r9,r12,r12
b Ltier_src
Ltier_train:
addo r3,g1,g1
addo 1,g1,g1
cmpobge g1,r4,Ltier_build
st g1,(r10)[r11*4]
Ltier_raw:
mov r12,g1
ld _ir_wall_live,r11
subo r11,g6,r11
ld _ylookup[g3*4],g0
lda (g0)[g2*2],g6
ld _centery,g0
subo g0,g3,g0
mulo g7,g0,g0
addo g0,g5,r4
mov g7,g3
addo 1,r3,g5
ldconst 320,r14
b {p}_ready
Ltier_empty:
ret
Ltier_build:
ld _ir_lit_count,r4
ldconst {LIT},r5
cmpobge r4,r5,Ltier_full
shlo 8,r4,r5
lda _ir_lit[r5*1],g1
st g1,(r10)[r11*4]
addo 1,r4,r4
st r4,_ir_lit_count
ld _ir_wall_live,r4
subo r4,g6,r4
lda _ir_pair_maps[r4*2],r4
mov g1,r5
lda 128(r12),r13
Ltier_fill:
"""
        + "".join(
            f"""ldob {i}(r12),r14
ldos (r4)[r14*2],r14
stos r14,{i * 2}(r5)
"""
            for i in range(16)
        )
        + f"""addo 16,r12,r12
lda 32(r5),r5
cmpobne r12,r13,Ltier_fill
b Ltier_lit
Ltier_full:
movl 0,r10
stl r10,8(r15)
b Ltier_raw
Ltier_miss:
movq g0,r4
movq g4,r8
callx _R_GetColumn
mov g0,r12
movq r4,g0
movq r8,g4
ld _texturewidthmask,r4
ld (r4)[g0*4],r4
and r4,g1,r6
ld _ir_tex+4[g0*8],r5
cmpobne 0,r5,Ltier_slot
ld _ir_tex_count,r5
addo 1,r4,r7
addo r7,r5,r7
ldconst {TEXELS},r13
cmpobg r7,r13,Ltier_raw
st r7,_ir_tex_count
shlo 4,r5,r5
lda _ir_lookup[r5*1],r5
stl r4,_ir_tex[g0*8]
Ltier_slot:
lda (r5)[r6*16],r15
ld _texturecolumnlump,r8
ld (r8)[g0*4],r8
ldis (r8)[r6*2],r8
ld _texturecolumnofs,r9
ld (r9)[g0*4],r9
ldos (r9)[r6*2],r9
cmpibge 0,r8,Ltier_comp_slot
mulo 28,r8,r8
ld _lumpinfo,r10
addo r10,r8,r8
ld 16(r8),r13
addo 20,r8,r8
b Ltier_verify
Ltier_comp_slot:
ld _texturecomposite,r8
lda (r8)[g0*4],r8
ld _texturecompositesize,r13
ld (r13)[g0*4],r13
setbit 31,r9,r9
Ltier_verify:
ld (r8),r14
cmpobe 0,r14,Ltier_raw
clrbit 31,r9,r6
addo r6,r14,r14
cmpobne r12,r14,Ltier_raw
movl 0,r10
mov 0,r11
lda 128(r6),r6
cmpobg r6,r13,Ltier_save
lda _ir_lookup,r10
subo r10,r15,r10
lda _ir_wallpages[r10*8],r10
ld _ir_wall_live,r11
shro 8,r11,r11
shlo 2,r11,r11
subo r11,r10,r10
mov 0,r11
Ltier_save:
stq r8,(r15)
b Ltier_raw
.comm _ir_tex,16384,4
.comm _ir_lookup,{TEXELS * 16},4
.comm _ir_tex_count,4,2
.comm _ir_lit,{LIT * 256},4
.comm _ir_wallpages,{TEXELS * 128},4
.comm _ir_lit_count,4,2
"""
        + block
    )
