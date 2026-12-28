"""Screen columns, lighting tables and sprite posts."""

TEXELS = 2560
LIT = 3200
HOT = 640
P = "LR_DrawColumnLow_b5_pair"


def segments(s):
    return immediate(s).replace("ld (g12)[g1*4],g1\nmov g1,g6", "ld (g12)[g1*4],g6")


def columns(s):
    # A halfword holds the sample counter until admission, then a page
    # offset in units of 16 bytes, biased by 16 KiB. One indexed lda
    # recovers the page address without a separate shift on a hit.
    assert HOT < 64 * 16 and (LIT + 64) * 16 <= 65536
    s = s.replace("ldconst 4096,r13", f"ldconst {TEXELS},r13").replace(
        "ldconst 3584,r5", f"ldconst {LIT},r5"
    )
    s = (
        s.replace("_ir_lookup,65536", f"_ir_lookup,{TEXELS * 16}")
        .replace("_ir_lit,917504", f"_ir_lit,{LIT * 256}")
        .replace("_ir_wallpages,524288", f"_ir_wallpages,{TEXELS * 64}")
    )
    s = s.replace("_ir_wallpages[r10*8]", "_ir_wallpages[r10*4]").replace(
        "shlo 2,r11,r11\nsubo r11,r10,r10", "shlo 1,r11,r11\nsubo r11,r10,r10"
    )
    s = s.replace("ld (r10)[r11*4],g1", "ldos (r10)[r11*2],g1").replace(
        "st g1,(r10)[r11*4]", "stos g1,(r10)[r11*2]"
    )
    s = s.replace(
        "Ltier_lit:",
        """lda _ir_lit-16384[g1*16],g1
Ltier_lit:""",
    )
    s = s.replace(
        "shlo 8,r4,r5\nlda _ir_lit[r5*1],g1\nstos g1,(r10)[r11*2]",
        """lda 64(r4),r5
shlo 4,r5,r5
stos r5,(r10)[r11*2]
shlo 8,r4,r5
lda _ir_lit[r5*1],g1""",
    )
    # Use one aligned quadword store per eight pre-shaded pairs.
    a = s.index("Ltier_fill:")
    b = s.index("b Ltier_lit", a)
    s = (
        s[:a]
        + "Ltier_fill:\n"
        + "".join(
            f"""ldob {2 * i}(r12),r{8 + i}
ldob {2 * i + 1}(r12),r14
ldos (r4)[r{8 + i}*2],r{8 + i}
ldos (r4)[r14*2],r14
shlo 16,r14,r14
or r14,r{8 + i},r{8 + i}
"""
            for i in range(4)
        )
        + """stq r8,(r5)
addo 8,r12,r12
addo 16,r5,r5
cmpobne r12,r13,Ltier_fill
"""
        + s[b:]
    )
    return (
        dispatch(hot_columns(runs(s)))
        + f"""
.align 4
.globl _ir_clipped
_ir_clipped:
mov g4,r4
bbs 31,r4,Lpost_slow
mulo g3,g5,r8
addo r4,r8,r8
shro 16,r8,r8
cmpobge r8,g2,Lpost_slow
addo 1,g5,g5
mov g7,r11
ldconst 320,r14
b {P}_post_ready
"""
    )


def runs(s):
    # For steps >= 2048 a texel covers at most 32 rows. Longer
    # magnifications can continue at the next block without resampling
    # out of bounds. Start from the first source sample in this run.
    for name, bits in [("_bounded", 16), ("", 25)]:
        loop = P + name
        a = s.index("mov 12,r11\nlda -3840(g6),g6\n" + loop + "_run:")
        b = s.index("ret\n", a) + 4
        s = (
            s[:a]
            + f"""lda -3840(g6),g6
{loop}_run:
andnot r4,r13,r8
divo g3,r8,r8
shro {bits},r4,r9
ldob (g1)[r9*1],r9
ldos (g2)[r9*2],r9
cmpobl 31,r8,{loop}_clip
{loop}_len:
addo 1,r8,r8
cmpobge r8,g5,{loop}_last
ldl {loop}_table[r8*8],r10
mulo g3,r8,r12
addo r12,r4,r4
subo r8,g5,g5
addo r10,g6,g6
bx (r11)
{loop}_clip:
mov 31,r8
b {loop}_len
{loop}_last:
ldl {loop}_table[g5*8],r10
mov 0,g5
addo r10,g6,g6
bx (r11)
.align 3
{loop}_table:
.long 0,0
"""
            + "".join(f".long {320 * i},{loop}_stores{i}\n" for i in range(1, 33))
            + "".join(
                f"{loop}_stores{i}:\nstos r9,{3840 - 320 * i}(g6)\n"
                for i in range(32, 0, -1)
            )
            + f"""cmpobne 0,g5,{loop}_run
ret
"""
            + s[b:]
        )
    return s


def masked(s):
    # The standard clipped path already knows the column, step and light.
    # Preserve the public scratch state even for entirely clipped posts.
    return s.replace(
        "_R_DrawMaskedColumn:\n",
        """_R_DrawMaskedColumn:
ld _ir_wall_live,g1
cmpobe 0,g1,Lmask_old
ld _colfunc,g2
lda _R_DrawColumnLow,g3
cmpobne g2,g3,Lmask_old
ld _dc_colormap,r14
subo g1,r14,r14
ldconst 7936,g1
cmpobg r14,g1,Lmask_old
ld _dc_iscale,r12
ldconst 0x7fffff,g1
cmpobg r12,g1,Lmask_old
ld _dc_x,r3
ldconst 160,g1
cmpobge r3,g1,Lmask_old
mov g0,r4
ldconst 255,r11
ldob (r4),g2
cmpobe g2,r11,Lmask_done
ld _dc_texturemid,r5
ld _sprtopscreen,r6
ld _spryscale,r7
ld _mfloorclip,g1
ldis (g1)[r3*2],r8
subo 1,r8,r8
ld _mceilingclip,g1
ldis (g1)[r3*2],r9
addo 1,r9,r9
ldconst 65535,r10
ld _centery,r15
Lmask_loop:
mulo g2,r7,g1
addo r6,g1,g1
ldob 1(r4),r13
addo r10,g1,g3
shri 16,g3,g3
mulo r13,r7,g4
addo g4,g1,g4
subo 1,g4,g4
shri 16,g4,g4
cmpible g4,r8,Lmask_end
mov r8,g4
Lmask_end:
st g4,_dc_yh
cmpibge g3,r9,Lmask_start
mov r9,g3
Lmask_start:
st g3,_dc_yl
cmpibg g3,g4,Lmask_next
cmpobe 0,r13,Lmask_next
addo 3,r4,g1
st g1,_dc_source
shlo 16,g2,g0
subo g0,r5,g0
subo g3,g4,g5
ld _ylookup[g3*4],g6
lda (g6)[r3*2],g6
subo r15,g3,g3
mulo r12,g3,g3
addo g0,g3,g4
mov r12,g3
mov r13,g2
mov r14,g7
callx _ir_clipped
Lmask_next:
lda 4(r4)[r13*1],r4
ldob (r4),g2
cmpobne g2,r11,Lmask_loop
st r5,_dc_texturemid
Lmask_done:
ret
Lmask_old:
""",
    )


def immediate(s):
    # Keep one biased fraction through the loop, restore it at the exit.
    a = s.index("Lopaque_entry:")
    z = (
        s[a:]
        .replace("ld _topfrac,r15", "ld _topfrac,r15\nlda 4095(r15),r15")
        .replace("lda 4095(r15),g1\nshri 12,g1,r6", "shri 12,r15,r6")
        .replace("st r15,_topfrac", "lda -4095(r15),r15\nst r15,_topfrac")
    )
    # Drop a redundant test of the invariant distance sign for normal
    # segments. Wide/negative distances use the general kernel.
    for prefix in ("Lopaque", "Lboth"):
        z = z.replace(f"bbc 31,g11,{prefix}_b0_mul0_sign1\nsubo g0,g3,g3\n", "")
    head = s[:a].replace(
        "ld _rw_distance,g11\nld _walllights,g12\ncmpobe 0,g8,Ldouble",
        "ld _rw_distance,g11\nbbs 31,g11,Lnegative_distance\nld _walllights,g12\ncmpobe 0,g8,Ldouble",
    )
    head = head.replace(
        "Lregular:\n", "Lnegative_distance:\nmovq r12,g8\nmov r11,g12\nLregular:\n"
    )
    return head + z


def hot_columns(s):
    # Avoid a second step test in the common raw path. It enters the
    # normal kernel only on a counter miss with step > 11264.
    s = s.replace(
        "stos g1,(r10)[r11*2]\nLtier_raw:",
        f"""stos g1,(r10)[r11*2]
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
lda _ir_pair_maps[r11*2],g2
addo 1,r3,g5
ldconst 320,r14
b {P}_normal
Ltier_raw:""",
    )
    return s


def dispatch(s):
    # The reviewed private paths emit at most 168 pixel pairs. Avoid
    # per-column multiplies for the destination end and the loop skip.
    for name in (P + "_post", P + "_normal", "Llit"):
        a = s.index("and 15,g5,r9", s.index(name + ":"))
        b = s.index(name + "_loop:", a)
        # Allow all 200 valid public rows, including the last partial group.
        table = "".join(
            f".long {-320 * (-i % 16)},{name}_loop_{-i % 16},{320 * i},0\n"
            for i in range(201)
        )
        s = (
            s[:a]
            + f"""ldq {name}_sizes[g5*16],r8
addo g6,r10,r11
addo r8,g6,g6
bx (r9)
.align 4
{name}_sizes:
"""
            + table
            + s[b:]
        )
    return s
