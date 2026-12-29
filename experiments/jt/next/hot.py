"""Exploit internal calling conventions only inside the reviewed renderer."""

from experiments.jt.sprint.lower import once, region


def edges(s):
    # The outgoing coordinates are mutated by the opening loops. Keep
    # their original pair for the next incident edge instead of reloading.
    s = region(
        s,
        "Ledge_b20:",
        "Ledge_finish:",
        """Ledge_b20:
mov r4,r5
mov r9,r6
addo 1,g14,g14
cmpoble g14,r10,Ledge_continue
""",
    )
    # If only the top changes the bottom always stays fixed. If only
    # the bottom changes the top always stays fixed. Skip both other
    # edge comparisons, including the case of previously empty ranges.
    s = region(
        s,
        "Ledge_bottom:",
        "Ledge_b1:",
        """Ledge_bottom:
cmpibl r6,r8,Lopen_bottom
cmpibl r6,r5,Ledge_same_top
Lclose_bottom:
mov r6,g0
callx _ir_project
subo 1,r6,r6
cmpible r6,r8,Ledge_same_top
cmpibge r6,r5,Lclose_bottom
Ledge_same_top:
mov r8,r6
addo 1,g14,g14
cmpoble g14,r10,Ledge_continue
b Ledge_finish
Lopen_bottom:
mov r8,r9
cmpibl r8,r7,Ledge_advance_bottom
Lstart_bottom:
st g14,_spanstart[r8*4]
subo 1,r8,r8
cmpible r8,r6,Ledge_advance_bottom
cmpibge r8,r7,Lstart_bottom
Ledge_advance_bottom:
mov r9,r6
addo 1,g14,g14
cmpoble g14,r10,Ledge_continue
b Ledge_finish
Ledge_diff:
ldob 343(r3)[g14*1],r8
cmpobne r6,r8,Ledge_b0
cmpibg r5,r7,Lopen_top
cmpibg r5,r6,Ledge_same_bottom
Lclose_top:
mov r5,g0
callx _ir_project
addo 1,r5,r5
cmpibge r5,r7,Ledge_same_bottom
cmpible r5,r6,Lclose_top
Ledge_same_bottom:
mov r7,r5
addo 1,g14,g14
cmpoble g14,r10,Ledge_continue
b Ledge_finish
Lopen_top:
mov r7,r4
cmpibg r7,r8,Ledge_advance_top
Lstart_top:
st g14,_spanstart[r7*4]
addo 1,r7,r7
cmpibge r7,r5,Ledge_advance_top
cmpible r7,r8,Lstart_top
Ledge_advance_top:
mov r4,r5
addo 1,g14,g14
cmpoble g14,r10,Ledge_continue
b Ledge_finish
Ledge_b0:
mov r7,r4
mov r8,r9
cmpibge r5,r7,Ledge_b5
""",
    )
    return s


def find(s):
    # A cached first match is valid only within the current append-only
    # plane generation. Clear on every new empty list. Full key verified.
    s = region(
        s,
        "Lfind_normal:",
        "Lfind_height:",
        """Lfind_normal:
ld _lastvisplane,r4
lda _visplanes,r5
cmpobe r4,r5,Lfind_first
and 15,g1,g6
ld _next_first[g6*4],g7
cmpobe 0,g7,Lfind_loop
ld (g7),g3
cmpobne g0,g3,Lfind_loop
ld 4(g7),g3
cmpobne g1,g3,Lfind_loop
ld 8(g7),g3
cmpobne g2,g3,Lfind_loop
mov g7,g0
ret
Lfind_first:
movq 0,r8
stq r8,_next_first
stq r8,_next_first+16
stq r8,_next_first+32
stq r8,_next_first+48
and 15,g1,g6
b Lfind_new
.comm _next_first,64,4
Lfind_loop:
ld (r5),g3
cmpobe g0,g3,Lfind_height
Lfind_next:
lda 664(r5),r5
cmpobl r5,r4,Lfind_loop
Lfind_new:
lda _visplanes+84992,g3
cmpobe r4,g3,Lfind_error
st r4,_next_first[g6*4]
stl g0,(r4)
st g2,8(r4)
ldconst 320,g1
ldconst 0xffffffff,g2
b Lplane_create
""",
    )
    return once(
        s,
        "mov r5,g0\nret\nLfind_error",
        "st r5,_next_first[g6*4]\nmov r5,g0\nret\nLfind_error",
    )


def sprite(s):
    # Private low-detail loop. A call rotates the local registers while
    # g8..g13 carry invariants across all posts. The private copy of
    # the pixel table uses g9 for the step and preserves the slow helper.
    import re

    loop = s[s.index("Lmask_loop:") : s.index("Lmask_old:")]
    table = s[s.index("Lpost_len:") : s.index(".align 4\nLsprite_column:")]
    loop += ".align 4\n" + table
    loop = loop.replace("st r5,_dc_texturemid\n", "")
    # Only the clipped helper can mutate dc_texturemid.
    loop = once(loop, "callx _ir_clipped", "callx _ir_clipped\nst r5,_dc_texturemid")
    regs = {
        "r14": "g8",
        "r12": "g9",
        "r5": "g10",
        "r6": "g11",
        "r7": "g12",
        "r15": "g13",
    }
    loop = re.sub(r"\br\d+\b", lambda m: regs.get(m[0], m[0]), loop)
    loop = re.sub(r"\bL", "Lfast_", loop)
    s = region(
        s,
        "Lsprite_column:",
        "Lsprite_empty:",
        """Lsprite_column:
ldconst 255,r11
ldob (g0),g2
cmpobe g2,r11,Lsprite_empty
mov g0,r4
mov g1,r3
ld _mfloorclip,g1
ldis (g1)[r3*2],r8
subo 1,r8,r8
ld _mceilingclip,g1
ldis (g1)[r3*2],r9
addo 1,r9,r9
ldconst 65536,r10
"""
        + loop,
    )
    s = once(
        s,
        "mov r11,g11\nld _spryscale,g12",
        "subo 1,r11,g11\nld _spryscale,g12\nmov g13,r11\nld _centery,g13",
    )
    s = once(s, "mov r7,g12\nb Lvis_done", "mov r7,g12\nmov r11,g13\nb Lvis_done")
    return s


def segments(s):
    # Dead loop-carried scale and top/bottom accumulations for flat-only
    # walls are needed at exit only. Unsigned mulo retains wrapping.
    for name, acc, step in (
        ("Lonly_floor", "r15", "r13"),
        ("Lonly_ceiling", "r10", "r14"),
    ):
        i = s.index(name + "_start:")
        j = s.index("ret\n", i)
        z = (
            s[i:j]
            .replace("addo r12,r11,r11\n", "")
            .replace(f"addo {step},{acc},{acc}\n", "")
        )
        s = (
            s[:i]
            + z.replace(
                name + "_start:\n",
                name
                + f"_start:\nsubo r8,r3,g0\nmulo r12,g0,g1\naddo g1,r11,r11\nmulo {step},g0,g1\naddo g1,{acc},{acc}\n",
            )
            + s[j:]
        )
    return s
