"""Private inner-loop lowering for the pinned v20 object.

Redirect one non-relocated word per loop after final -r placement. The
original prologue, exits, optional hashes and presentation are untouched.
"""

import re
import struct
from jt_next import factor


def lower():
    # AARRGGBB -> BBGGRRAA. Stitch the three consecutive output words
    # with modify to discard each alpha, including nonzero alpha bytes.
    width = factor(64, 18, 4, lines=20)
    s = """
.text
.align 4
.globl _next_rgb
_next_rgb:
mov g13,g0
lda 1024(g1),g7
ldconst 0xffffff,g4
ldconst 65535,g5
ldconst 255,g6
Lrgb:
"""
    for i in range(width):
        s += f"""ldq {i * 16}(g1),r8
bswap r8,r8
bswap r9,r9
bswap r10,r10
bswap r11,r11
shro 8,r8,r8
shlo 16,r9,r12
modify g4,r8,r12
shro 16,r9,r9
shlo 8,r10,r13
modify g5,r9,r13
shro 24,r10,r10
modify g6,r10,r11
st r12,{12 * i}(g0)
st r13,{12 * i + 4}(g0)
st r11,{12 * i + 8}(g0)
"""
    return (
        s
        + f"""lda {16 * width}(g1),g1
lda {12 * width}(g0),g0
cmpobne g1,g7,Lrgb
bx _doom_nl_DG_DrawFrame+396
"""
        + """
.align 4
.globl _next_anim
_next_anim:
ld _leveltime,r8
ld _flattranslation,r9
ld _texturetranslation,r10
ld _lastanim,r11
Lanim:
ld 8(g0),g1
ld 12(g0),g7
addo g1,g7,g4
cmpible g4,g1,Lanim_next
ld 16(g0),g5
divi g5,r8,g5
ld (g0),g6
mov r9,g3
cmpobe 0,g6,Lanim_table
mov r10,g3
Lanim_table:
mov g1,r4
Lanim_loop:
addo r4,g5,g6
remi g7,g6,g6
addo g1,g6,g6
st g6,(g3)[r4*4]
addo 1,r4,r4
cmpibg g4,r4,Lanim_loop
Lanim_next:
addo 20,g0,g0
cmpobg r11,g0,Lanim
bx _P_UpdateSpecials+180

.align 4
.globl _next_clips
_next_clips:
cmpibge 0,g4,Lclips_done
ldos _viewheight,g7
lda _ceilingclip,g6
lda _floorclip,g5
ldconst 0xffffffff,g0
cmpobg 8,g4,Lclips_tail
shlo 16,g7,g1
or g1,g7,r8
mov r8,r9
movl r8,r10
mov g0,r4
mov g0,r5
movl r4,r6
Lclips_body:
stq r8,(g5)
stq r4,(g6)
addo 16,g5,g5
addo 16,g6,g6
subo 8,g4,g4
cmpoble 8,g4,Lclips_body
cmpobe 0,g4,Lclips_done
Lclips_tail:
stos g7,(g5)
stos g0,(g6)
addo 2,g5,g5
addo 2,g6,g6
subo 1,g4,g4
cmpobne 0,g4,Lclips_tail
Lclips_done:
bx _R_ClearPlanes+64
"""
    )


def redirect(path, link):
    data = bytearray(path.read_bytes())
    text = link.read_text()

    def address(sym):
        [a] = re.findall(r"^\s*(0x\w+)\s+_" + sym + r"$", text, re.M)
        return int(a, 16)

    assert data[:6] == b"\x7fELF\1\1"
    off = struct.unpack_from("<I", data, 32)[0]
    size, n = struct.unpack_from("<HH", data, 46)
    sections = [struct.unpack_from("<10I", data, off + i * size) for i in range(n)]
    [idx] = [i for i, h in enumerate(sections) if h[2] & 4]
    section = sections[idx]
    for sym, at, expected, name in [
        ("doom_nl_DG_DrawFrame", 336, "1d16805c", "rgb"),
        ("P_UpdateSpecials", 64, "08202490", "anim"),
        ("R_ClearPlanes", 8, "3820053b", "clips"),
    ]:
        pc = address(sym) + at
        target = address("next_" + name)
        delta = target - pc
        assert delta % 4 == 0 and 0 < delta < 0x800000 and target < section[5]
        for h in sections:
            if h[1] in (4, 9) and h[7] == idx:
                assert all(
                    struct.unpack_from("<I", data, p)[0] != pc
                    for p in range(h[4], h[4] + h[5], h[9])
                )
        start = section[4] + pc
        assert data[start : start + 4].hex() == expected
        struct.pack_into("<I", data, start, 0x08000000 | delta)
    path.write_bytes(data)


if __name__ == "__main__":
    import sys
    from pathlib import Path

    redirect(*map(Path, sys.argv[1:]))
