"""Late specialization for the pinned v20 low-detail renderers and newlib."""

import json
import sys
from pathlib import Path

from experiments.pairs.walls import cache, capture
from experiments.six.record import sha
from validate import require


def colors(prefix, fallback):
    # v20 holds its immutable COLORMAP lump PU_STATIC. Expand the first
    # 32 normal tables once, on target, and leave all other tables alone.
    return f"""ld _ir_pair_base,r12
cmpobe 0,r12,{prefix}_cold
subo r12,g2,r11
ldconst 7936,r10
cmpoble r11,r10,{prefix}_ready
{prefix}_cold:
ldconst 7936,r10
ld _colormaps,r12
cmpobe 0,r12,{fallback}
subo r12,g2,r11
cmpobg r11,r10,{fallback}
st r12,_ir_pair_base
lda _ir_pair_maps,r8
ldconst 8192,r9
ldconst 257,r10
{prefix}_init:
ldob (r12),r13
mulo r10,r13,r13
stos r13,(r8)
addo 1,r12,r12
addo 2,r8,r8
subo 1,r9,r9
cmpobne 0,r9,{prefix}_init
{prefix}_ready:
lda _ir_pair_maps[r11*2],g2
"""


def column(asm):
    head, fallback = asm.split("ldconst 0xffffffff,r13\n")
    # Keep the error path, which can return with modified globals.
    p = "LR_DrawColumnLow_b5_pair"
    # Fall through from validated inputs without reloading x or yl.
    head = head.replace("cmpibl g2,r10,LR_DrawColumnLow_b5", f"cmpibl g2,r10,{p}_valid")
    head = head.replace(
        "ld _dc_x,g1\nld _dc_yl,g2", f"ld _dc_x,g3\nld _dc_yl,g1\n{p}_valid:\nmov g1,g2"
    )
    head = head.replace("shlo 1,g1,g1", "shlo 1,g3,g1")
    fast = f"""bbs 0,g6,{p}_old
addo 1,g6,r8
cmpobne g7,r8,{p}_old
cmpibge 0,g0,{p}_wrap
"""
    # Prove signed 16.16 monotone endpoints. Limit the step before
    # multiplying by at most 199, so the endpoint test cannot wrap.
    fast += f"""cmpobg g5,r10,{p}_old
ldconst 0x7fffff,r8
cmpobg g3,r8,{p}_old
bbs 31,r4,{p}_old
shro 16,r4,r8
cmpobge r8,g0,{p}_old
subo 1,g5,r8
mulo g3,r8,r8
addo r4,r8,r8
shro 16,r8,r8
cmpobge r8,g0,{p}_old
bbs 15,r8,{p}_old
"""
    fast += colors(p + "_post", p + "_old")
    fast += f"""b {p}_post
{p}_wrap:
"""
    fast += colors(p, p + "_old")
    # A run ends just before crossing a texture boundary. A computed
    # branch enters the last k stores in a 12-row block (one word each).
    fast += f"""ldconst 11264,r8
cmpobg g3,r8,{p}_normal
cmpobe 0,g3,{p}_normal
cmpobg 12,g5,{p}_normal
ldconst 0x1ffffff,r13
shlo 9,r4,r4
shlo 9,g3,g3
mov 12,r11
ldconst 320,r14
lda -3840(g6),g6
{p}_run:
andnot r4,r13,r8
divo g3,r8,r8
addo 1,r8,r8
cmpobge 12,r8,{p}_limit
mov 12,r8
{p}_limit:
cmpoble r8,g5,{p}_take
mov g5,r8
{p}_take:
shro 25,r4,r9
ldob (g1)[r9*1],r9
ldos (g2)[r9*2],r9
mulo g3,r8,r10
addo r10,r4,r4
mulo r8,r14,r10
addo g6,r10,g6
subo r8,g5,g5
subo r8,r11,r8
bx {p}_stores[r8*4]
{p}_stores:
"""
    fast += "".join(f"stos r9,{i * 320 or ''}(g6)\n" for i in range(12))
    fast += f"""{p}_after:
cmpobne 0,g5,{p}_run
ret
{p}_normal:
shlo 9,r4,r4
shlo 9,g3,g3
"""
    for mode, shift in (("normal", 25), ("post", 16)):
        label = p + "_" + mode + "_loop"
        if mode == "post":
            fast += p + "_post:\n"
        # Enter the unrolled body at row (-count mod 8). Each row is
        # five single-word instructions. Only the base is biased.
        fast += f"""subo g5,0,r9
and 7,r9,r9
ldconst 320,r11
mulo r11,r9,r8
subo r8,g6,g6
addo r9,g5,g5
mulo 20,r9,r9
bx {label}[r9*1]
{label}:
"""
        for i in range(8):
            fast += f"""shro {shift},r4,r8
ldob (g1)[r8*1],r8
ldos (g2)[r8*2],r8
stos r8,{320 * i or ""}(g6)
addo g3,r4,r4
"""
        fast += f"""lda 2560(g6),g6
subo 8,g5,g5
cmpobne 0,g5,{label}
ret
"""
    return (
        head
        + fast
        + p
        + "_old:\nldconst 0xffffffff,r13\n"
        + fallback
        + """.comm _ir_pair_base,4,2
.comm _ir_pair_maps,16384,4
"""
    )


def span(asm):
    p = "LR_DrawSpanLow_b5_pair"
    head, tail = asm.split("ldconst 0xfc0,r14\n")
    fast = (
        f".globl LR_DrawSpanLow_b5_packed\nLR_DrawSpanLow_b5_packed:\nbbs 0,g0,{p}_old\n"
        + colors(p, p + "_old")
    )
    fast += f"""ldconst 0xfc0,r14
cmpobe 0,g5,{p}_done
subo g5,0,r9
and 15,r9,r9
addo r9,g5,g5
shlo 1,r9,r8
subo r8,g0,g0
mulo 28,r9,r9
bx {p}_bulk[r9*1]
{p}_bulk:
"""

    def sample(i):
        return f"""shro 4,g3,r4
shro 26,g3,r5
modify r14,r4,r5
ldob (g1)[r5*1],r5
ldos (g2)[r5*2],r5
stos r5,{2 * i or ""}(g0)
addo g4,g3,g3
"""

    fast += "".join(sample(i) for i in range(16))
    fast += f"""lda 32(g0),g0
subo 16,g5,g5
cmpobne 0,g5,{p}_bulk
{p}_done:
ret
{p}_old:
"""
    return head + fast + "ldconst 0xfc0,r14\n" + tail


def plane(asm):
    # The low-detail tail consumes the original four coordinate words.
    # Preserve the global stores and the path for arbitrary callbacks.
    for axis, reg in (("x", "r12"), ("y", "r13")):
        slot = f"_cached{axis}step[r4*4]"
        dst = f"_ds_{axis}step"
        asm = asm.replace(
            f"ld {slot},g0\nst g0,{dst}", f"ld {slot},{reg}\nst {reg},{dst}"
        )
        asm = asm.replace(
            f"or g2,g3,g0\nst g0,{slot}\nst g0,{dst}",
            f"or g2,g3,{reg}\nst {reg},{slot}\nst {reg},{dst}",
        )
    asm = asm.replace(
        "addo g0,r9,g0\nst g0,_ds_xfrac", "addo g0,r9,r14\nst r14,_ds_xfrac"
    )
    asm = asm.replace(
        "subo g0,g1,g0\nst g0,_ds_yfrac", "subo g0,g1,r15\nst r15,_ds_yfrac"
    )
    # Fold moves on both branches of the cached-distance test.
    asm = asm.replace("or g2,g3,g0\nmov g0,r8", "or g2,g3,r8")
    asm = asm.replace("or g2,g3,g0\nmov g0,r7", "or g2,g3,r7")
    for operand, reg in (("g0", "r7"), ("g1", "r8")):
        block = f"mov {reg},{operand}\nemul g0,g1,g2\n"
        while block in asm:
            a, b = asm.split(block, 1)
            correction, tail = b.split("shlo 16,g3,g3\n", 1)
            asm = (
                a
                + ("emul g0,g1,g2\n" + correction).replace(operand, reg)
                + "shlo 16,g3,g3\n"
                + tail
            )
    old = "st r5,_ds_x1\nst r6,_ds_x2\nld _spanfunc,g0\nbx (g0)"
    require(asm.count(old) == 1, "plane tail")
    return asm.replace(
        old,
        """ld _spanfunc,g1
lda _R_DrawSpanLow,g2
cmpobne g1,g2,LR_MapPlane_b11_generic
ldconst 320,r8
cmpobge r6,r8,LR_MapPlane_b11_generic
ldconst 200,r8
cmpobg r4,r8,LR_MapPlane_b11_generic
cmpobg r5,r6,LR_MapPlane_b11_generic
mov g0,g2
ldconst 65535,r9
shlo 10,r14,g3
shri 6,r15,g1
modify r9,g1,g3
shlo 10,r12,g4
shri 6,r13,g1
modify r9,g1,g4
shlo 1,r5,g1
st g1,_ds_x1
shlo 1,r6,g0
st g0,_ds_x2
ld _ylookup[r4*4],g0
ld _columnofs[g1*4],g1
addo g1,g0,g0
ld _ds_source,g1
subo r5,r6,g5
addo 1,g5,g5
bx LR_DrawSpanLow_b5_packed
LR_MapPlane_b11_generic:
st r5,_ds_x1
st r6,_ds_x2
bx (g1)""",
    )


def fixed_copy(size, alignment):
    # Both pointers have the same low two bits. Peel only enough to
    # reach a word boundary. Select the widest safe operation each time.
    offset = 0
    code = []
    while offset < size:
        for width, suffix in ((4, ""), (2, "os"), (1, "ob")):
            if (alignment + offset) % width == 0 and offset + width <= size:
                code.extend(
                    [
                        f"ld{suffix} {offset or ''}(g1),g5",
                        f"st{suffix} g5,{offset or ''}(g0)",
                    ]
                )
                offset += width
                break
    return "\n".join(code) + "\nret\n"


def small_copies(p):
    # The 12-byte clip and 39-byte status bar transfers dominate calls
    # in the profile. Dispatch by actual length and alignment only.
    code = f"""cmpobe 12,g2,{p}_12
ldconst 39,g4
cmpobne g4,g2,{p}_general
xor g0,g1,g4
and 3,g4,g4
cmpobne 0,g4,{p}_general
and 3,g0,g4
cmpobe 1,g4,{p}_39_1
cmpobe 3,g4,{p}_39_3
cmpobe 2,g4,{p}_39_2
"""
    for a in (0, 1, 2, 3):
        code += f"{p}_39_{a}:\n" + fixed_copy(39, a)
    code += f"""{p}_12:
xor g0,g1,g4
and 3,g4,g4
cmpobne 0,g4,{p}_general
bbs 0,g0,{p}_general
bbs 1,g0,{p}_12_half
{fixed_copy(12, 0)}{p}_12_half:
{fixed_copy(12, 2)}{p}_general:
"""
    return code


def copy(asm):
    p = "Ldoom_nl_memcpy_b"
    # Both pointers even, at least one not word aligned.
    half = f"""{p}4:
bbs 0,g4,{p}4_byte
cmpobg 16,g2,{p}4_small
{p}4_half:
"""
    for i in range(0, 16, 2):
        half += f"ldos {i or ''}(g1),g5\nstos g5,{i or ''}(g3)\n"
    half += f"""addo 16,g1,g1
addo 16,g3,g3
subo 16,g2,g2
cmpoble 16,g2,{p}4_half
{p}4_small:
cmpobg 2,g2,{p}5
{p}4_two:
ldos (g1),g5
stos g5,(g3)
addo 2,g1,g1
addo 2,g3,g3
subo 2,g2,g2
cmpoble 2,g2,{p}4_two
b {p}5
{p}4_byte:
"""
    asm = asm.replace("mov g0,g3", small_copies(p) + "mov g0,g3")
    # g4 holds payload bytes after the first iteration, never alignment.
    asm = asm.replace(f"cmpoble 4,g2,{p}4\n", f"cmpoble 4,g2,{p}4_byte\n")
    return asm.replace(p + "4:\n", half)


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    output = {}
    for name, fn in dict(
        R_DrawColumnLow=column,
        R_DrawSpanLow=span,
        R_MapPlane=plane,
        doom_nl_memcpy=copy,
        AM_drawWalls=cache,
        AM_drawFline=capture,
    ).items():
        path = (
            root / "cross" / (name + ".cross.s")
            if name != "AM_drawFline"
            else root / (name + ".ir.s")
        )
        require(sha(path) == pins[name], name)
        output[name] = fn(path.read_text())
    return output


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, asm in generate(root).items():
        (root / "pairs" / (name + ".pair.s")).write_text(asm)
