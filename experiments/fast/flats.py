"""Interleave sixteen 64x64 flats so packed Y needs no shift per sample."""

# The pinned WAD has stable translated lump numbers. Limit both the number
# of resident flats and the work spent shading uncommon flat/light pairs.
LIMIT = 16
PAGES = 64
THRESHOLD = 8192
MAX_FLATS = 2048


def planes(s):
    # r4 is the translated lump. Both the unshaded and shaded banks are
    # immutable once published. Remember palette identity for the whole bank.
    gate = f"""ld _firstflat,g0
subo g0,r4,g0
ldconst {MAX_FLATS},g3
cmpobge g0,g3,Lmedian_generic
ld _ir_flat_palette,g3
cmpobe g1,g3,Lflat_live
cmpobne 0,g3,Lmedian_generic
st g1,_ir_flat_palette
Lflat_live:
ld _ir_flat_slot[g0*4],g5
cmpobne 0,g5,Lflat_found
ld _ir_flat_count,g5
cmpobe {LIMIT},g5,Lmedian_generic
callx Lflat_copy
Lflat_found:
subo 1,g5,g5
mov r6,g0
mov r5,g3
mov r7,g4
callx Lmedian_sweep"""
    s = s.replace("mov r6,g0\nmov r5,g3\nmov r7,g4\ncallx Lmedian_sweep", gate)
    a = s.index("ld _ds_source,g9")
    b = s.index("ldconst 65535,g12", a)
    s = (
        s[:a]
        + """shlo 6,g5,g0
lda _ir_sparse[g0*1],g9
ld _planezlight,g10
lda _ir_shades[g0*2],g11
"""
        + s[b:]
    )
    # Word loads on an aligned source, byte loads otherwise.
    s += """Lflat_copy:
ld _ds_source,r4
shlo 6,g5,r5
lda _ir_sparse[r5*1],r5
lda 4096(r4),r6
and 3,r4,r7
cmpobne 0,r7,Lflat_byte
Lflat_row:
"""
    for i in range(0, 64, 4):
        s += f"ld {i}(r4),r8\nst r8,{i}(r5)\n"
    return (
        s
        + f"""lda 64(r4),r4
lda 1024(r5),r5
cmpobl r4,r6,Lflat_row
b Lflat_publish
Lflat_byte:
lda 64(r4),r7
Lflat_pixel:
ldob (r4),r8
stob r8,(r5)
addo 1,r4,r4
addo 1,r5,r5
cmpobl r4,r7,Lflat_pixel
lda 960(r5),r5
cmpobl r4,r6,Lflat_byte
Lflat_publish:
addo 1,g5,g5
st g5,_ir_flat_count
st g5,_ir_flat_slot[g0*4]
ret
.comm _ir_flat_palette,4,2
.comm _ir_flat_slot,{MAX_FLATS * 4},4
.comm _ir_flat_count,4,2
.comm _ir_sparse,65536,4
.comm _ir_shades,{LIMIT * 32 * 4},4
.comm _ir_shade_count,4,2
.comm _ir_shaded,{PAGES * 8192},4
"""
    )


def project(s):
    # Every public or private projection cache miss also refreshes the
    # packed step. A zero-height hit inherits the same bits as the old cache.
    for prefix, mask in [("LR_MapPlane", "r11"), ("Lrow", "g12")]:
        tag = "st r13,_cachedystep[r4*4]\n"
        pos = s.index(tag, s.index(prefix + "_b7:")) + len(tag)
        init = "ldconst 65535,r9\n" if prefix == "LR_MapPlane" else ""
        mask = "r9" if init else mask
        s = (
            s[:pos]
            + init
            + f"""shlo 10,r12,g4
shri 6,r13,g1
modify {mask},g1,g4
st g4,_ir_packedstep[r4*4]
"""
            + s[pos:]
        )
    a = s.index("_ir_project:")
    body = s[a:].replace(
        "ld _cachedxstep[r4*4],r12\nld _cachedystep[r4*4],r13",
        "ld _ir_packedstep[r4*4],g4",
    )
    body = body.replace(
        "shlo 10,r12,g4\nshri 6,r13,g1\nmodify g12,g1,g4\nld _ylookup", "ld _ylookup"
    )
    body = body.replace(
        "lda (g11)[g2*2],g2",
        """ld _ir_flat_palette,r11
subo r11,g2,r11
shro 8,r11,r11
ld (g11)[r11*4],g1""",
    )
    body = body.replace(
        "shri 6,r15,g1\nmodify g12,g1,g3", "shri 6,r15,r9\nmodify g12,r9,g3"
    )
    body = body.replace("mov g9,g1\n", "").replace(
        "bx LR_DrawSpanLow_b5_lit",
        """cmpoble g1,g12,Lrow_cold
bx _ir_shaded_span
Lrow_cold:
addo g5,g1,g1
ldconst """
        + str(THRESHOLD)
        + """,r9
cmpobl g1,r9,Lrow_count
ld _ir_shade_count,r8
ldconst """
        + str(PAGES)
        + """,r9
cmpobge r8,r9,Lrow_plain
callx Lrow_fill
bx _ir_shaded_span
Lrow_count:
st g1,(g11)[r11*4]
Lrow_plain:
shlo 8,r11,r11
lda _ir_pair_maps[r11*2],g2
mov g9,g1
bx _ir_sparse_span""",
    )
    return (
        s[:a]
        + body
        + """Lrow_fill:
ld _ir_shade_count,r4
and 15,r4,r5
shlo 7,r5,r5
shro 4,r4,r6
shlo 17,r6,r6
addo r5,r6,r6
lda _ir_shaded[r6*1],g1
mov g1,r7
mov g9,r8
ldconst 64,r9
ld _ir_flat_palette,r10
subo r10,g2,r10
shro 8,r10,r11
lda _ir_pair_maps[r10*2],r10
Lshade_row:
"""
        + "".join(
            f"""ldob {i}(r8),r12
ldos (r10)[r12*2],r12
stos r12,{2 * i}(r7)
"""
            for i in range(64)
        )
        + """lda 1024(r8),r8
lda 2048(r7),r7
subo 1,r9,r9
cmpobne 0,r9,Lshade_row
st g1,(g11)[r11*4]
addo 1,r4,r4
st r4,_ir_shade_count
ret
.comm _ir_packedstep,804,4
"""
    )


def spans(s):
    # Packed X occupies bits 26..31, Y occupies 10..15. Source row stride
    # is 1024 elements. Partial blocks enter at the appropriate store offset.
    for shaded, name in [(False, "sparse"), (True, "shaded")]:
        label = f"_ir_{name}_span"
        load = (
            "ldos (g1)[r5*2],r5" if shaded else "ldob (g1)[r5*1],r5\nldos (g2)[r5*2],r5"
        )
        s += f""".align 4
.globl {label}
{label}:
ldconst 0xfc00,r14
subo g5,0,r9
and 31,r9,r9
lda (g0)[g5*2],r10
shlo 1,r9,r8
subo r8,g0,g0
mulo {20 if shaded else 24},r9,r9
bx L{name}_bulk[r9*1]
L{name}_bulk:
"""
        for i in range(32):
            s += f"""shro 26,g3,r5
modify r14,g3,r5
{load}
stos r5,{i * 2 or ""}(g0)
addo g4,g3,g3
"""
        s += f"""lda 64(g0),g0
cmpobne g0,r10,L{name}_bulk
ret
"""
    return s
