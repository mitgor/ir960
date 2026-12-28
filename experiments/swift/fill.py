"""Generate exact, naturally aligned fills for frequent visplane sizes."""


def stores(offset, n):
    code = []
    pos = 0
    while pos < n:
        for size, insn in [
            (16, "stq"),
            (8, "stl"),
            (4, "st"),
            (2, "stos"),
            (1, "stob"),
        ]:
            if (offset + pos) % size == 0 and pos + size <= n:
                code.append(f"{insn} r4,{pos}(g0)")
                pos += size
                break
    return "\n".join(code) + "\nret\n"


def clear(s):
    return s.replace(
        "_doom_nl_memset:\n",
        """_doom_nl_memset:
ldconst 320,g3
cmpobne g2,g3,Lother_fill
and 15,g0,g4
cmpobe 5,g4,Lplane_fill
cmpobne 13,g4,Lgeneral_fill
Lplane_fill:
ldconst 255,r4
and r4,g1,r4
ldconst 0x1010101,r5
mulo r4,r5,r4
mov r4,r5
movl r4,r6
cmpobe 13,g4,Lplane_13
"""
        + stores(5, 320)
        + """Lplane_13:
"""
        + stores(13, 320)
        + """Lother_fill:
cmpobne 0,g1,Lgeneral_fill
and 15,g0,g4
cmpobne 0,g4,Lgeneral_fill
movq 0,r4
cmpobe 16,g2,Lsingle_fill
ldconst 800,g3
cmpobne g3,g2,Lgeneral_fill
"""
        + stores(0, 800)
        + """Lsingle_fill:
stq r4,(g0)
ret
Lgeneral_fill:
""",
    )


def thinkers(s):
    # Inline only the stationary object path. Unusual movement, respawn
    # flags and state transitions still use the full callback.
    return (
        s.replace("lda _thinkercap,r3", "lda _thinkercap,r3\nlda _P_MobjThinker,r5")
        .replace(
            "ld 8(r4),g0\ncmpobe g0,r11,LP_RunThinkers_b5",
            """ld 8(r4),g0
cmpobne g0,r5,Ldispatch_other
and 12,r4,g1
bx Lobject_load[g1*8]
.align 5
Lobject_load:
ldl 72(r4),g2
ld 80(r4),g1
ldt 96(r4),r8
or g2,g3,g2
or g1,g2,g2
b Lobject_ready
.align 5
Lobject_4:
ld 72(r4),g1
ldl 76(r4),g2
ldq 92(r4),r8
or g2,g3,g2
or g1,g2,g2
mov r9,r8
mov r11,r10
b Lobject_ready
Lobject_8:
ldt 72(r4),g4
ld 96(r4),r8
ld 104(r4),r10
or g4,g5,g2
or g6,g2,g2
b Lobject_ready
.align 5
Lobject_12:
ldq 68(r4),g4
ld 96(r4),r8
ld 104(r4),r10
or g5,g6,g2
or g7,g2,g2
Lobject_ready:
cmpobne 0,g2,LP_RunThinkers_b4
bbs 24,r10,LP_RunThinkers_b4
ld 20(r4),g2
ld 56(r4),g3
cmpobne g2,g3,LP_RunThinkers_b4
cmpobe r8,r7,Lsleep
cmpdeco 1,r8,g2
be LP_RunThinkers_b4
st g2,96(r4)
ld 4(r4),r4
cmpobne r4,r3,LP_RunThinkers_b2
ret
Lsleep:
bbc 22,r10,LP_RunThinkers_b6
b LP_RunThinkers_b4
Ldispatch_other:
cmpobe g0,r7,LP_RunThinkers_b5""",
        )
        .replace("ldconst 0xffffffff,r11", "ldconst 0xffffffff,r7")
    )
