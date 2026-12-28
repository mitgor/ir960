"""Reuse horizontal rays and group infrequently lit flats into compact tiles."""


def planes(s):
    # The unshaded bank is made of contiguous 64x64 tiles. Interleaving
    # its rows across 16 flats caused avoidable conflicts in the 4 KiB model.
    s = s.replace(
        "shlo 6,g5,g0\nlda _ir_sparse[g0*1],g9",
        "shlo 12,g5,g0\nlda _ir_sparse[g0*1],g9\nshlo 6,g5,g0",
    )
    s = (
        s.replace("shlo 6,g5,r5", "shlo 12,g5,r5")
        .replace("lda 1024(r5),r5", "lda 64(r5),r5")
        .replace("lda 960(r5),r5\n", "")
    )
    # Carry the right edge to the next iteration when both bounds match.
    s = s.replace(
        """Ledge_next:
ldob 20(r3)[r4*1],r5
ldob 21(r3)[r4*1],r7
ldob 342(r3)[r4*1],r6
ldob 343(r3)[r4*1],r8
cmpobne r5,r7,Ledge_b0
cmpobe r6,r8,Ledge_b20""",
        """Ledge_next:
ldob 20(r3)[r4*1],r5
ldob 342(r3)[r4*1],r6
Ledge_continue:
ldob 21(r3)[r4*1],r7
cmpobne r5,r7,Ledge_diff
ldob 343(r3)[r4*1],r8
cmpobne r6,r8,Ledge_b5
addo 1,r4,r4
cmpoble r4,r10,Ledge_continue
b Ledge_finish
Ledge_diff:
ldob 343(r3)[r4*1],r8""",
    ).replace("movq r12,g8\nmov r11,g12", "Ledge_finish:\nmovq r12,g8\nmov r11,g12")
    # g11 is biased for indexing via the light pointer, not a loaded base.
    s = s.replace(
        "lda _ir_shades[g0*2],g11",
        """lda _ir_shades[g0*2],g11
shro 8,g1,g1
shlo 2,g1,g1
subo g1,g11,g11""",
    )
    # Keep the view angle in scratch register g13 for the private sweep.
    return s.replace("Lmedian_sweep:\n", "Lmedian_sweep:\nld _viewangle,g13\n")


def project(s):
    a = s.index("Lrow_b8:")
    b = s.index("shri 20,r7,g0", a)
    # Pinned viewport and angle tables are constant. Cache exact, unrounded
    # ray components by x. Use the zero distance scale as the cold marker.
    s = (
        s[:a]
        + """Lrow_b8:
ldq _ir_rays[r5*16],r8
cmpobne g13,r8,Lray_miss
cmpobe 0,r9,Lray_miss
Lray_hit:
emul r7,r9,g2
bbc 31,r7,Lray_len
subo r9,g3,g3
Lray_len:
shlo 16,g3,g3
shro 16,g2,g2
or g2,g3,r8
emul r10,r8,g2
emul r11,r8,r12
bbc 31,r8,Lray_signs
subo r10,g3,g3
subo r11,r13,r13
Lray_signs:
bbc 31,r10,Lray_cos
subo r8,g3,g3
Lray_cos:
bbc 31,r11,Lray_sin
subo r8,r13,r13
Lray_sin:
shlo 16,g3,g3
shro 16,g2,g2
or g2,g3,g0
addo g0,g6,r14
shlo 16,r13,r13
shro 16,r12,r12
or r12,r13,r15
subo r15,g7,r15
"""
        + s[b:]
    )
    s = s.replace(
        "ld _ir_flat_palette,r11\nsubo r11,g2,r11\nshro 8,r11,r11", "shro 8,g2,r11"
    )
    s = s.replace(
        "Lrow_plain:\nshlo 8,r11,r11",
        "Lrow_plain:\nld _ir_flat_palette,r11\nsubo r11,g2,r11",
    )
    s = s.replace("shro 8,r10,r11", "shro 8,g2,r11").replace(
        "lda 1024(r8),r8", "lda 64(r8),r8"
    )
    # Each entry gives the negative skip distance, entry PC, mask and
    # positive end distance. Widths 1..160 have passed the sweep guard.
    s = s.replace(
        "bx _ir_shaded_span",
        """ldq Lwidth[g5*16],r12
addo g0,r15,r10
addo g0,r12,g0
bx (r13)""",
    )
    s += ".align 4\nLwidth:\n" + "".join(
        f".long {-2 * (-k % 32)},_ir_bulk+{20 * (-k % 32)},64512,{2 * k}\n"
        for k in range(161)
    )
    return (
        s
        + """Lray_miss:
mov g13,r8
ld _distscale[r5*4],r9
ld _xtoviewangle[r5*4],g1
addo g13,g1,g1
shro 19,g1,g1
ld _finecosine,g0
ld (g0)[g1*4],r10
ld _finesine[g1*4],r11
stq r8,_ir_rays[r5*16]
b Lray_hit
.comm _ir_rays,2560,4
"""
    )


def spans(s):
    # Unshaded tiles use the original dense 64x64 span kernel.
    a = s.index(".globl _ir_sparse_span")
    b = s.index(".globl _ir_shaded_span")
    b = s.index("Lshaded_bulk:", b)
    return (
        s[:a]
        + """.globl _ir_sparse_span
_ir_sparse_span:
b LR_DrawSpanLow_b5_lit
.globl _ir_bulk
_ir_bulk:
"""
        + s[b:]
    )
