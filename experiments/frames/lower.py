"""Late v20 schedules for full 3D frames."""

import json
import sys
from pathlib import Path

from experiments.frames.opaque import advance, planes, segments
from experiments.six.record import sha
from validate import require


def columns(s):
    # Positive posts reaching this label have both endpoints in range.
    # Count repeated texels in native 16.16 units, without modulo 128.
    p = "LR_DrawColumnLow_b5_pair"
    body = s[s.index(p + "_run:") : s.index(p + "_normal:")]
    body = body.replace(p + "_", p + "_bounded_").replace(
        "shro 25,r4,r9", "shro 16,r4,r9"
    )
    s = s.replace(
        f"b {p}_post\n",
        f"""ldconst 11264,r8
cmpobg g3,r8,{p}_post
cmpobe 0,g3,{p}_post
cmpobg 12,g5,{p}_post
ldconst 65535,r13
mov 12,r11
lda -3840(g6),g6
"""
        + body,
    )

    # Stores past byte offset 4095 need a second word. Use labels for
    # remainder entry instead of assuming a fixed instruction size.
    for mode, shift in (("normal", 25), ("post", 16)):
        label = f"{p}_{mode}_loop"
        start = s.index("subo g5,0,r9", s.index(f"{p}_{mode}:"))
        end = s.index("ret\n", start) + 4
        bulk = f"""subo g5,0,r9
and 15,r9,r9
mulo r14,g5,r11
addo g6,r11,r11
mulo r14,r9,r8
subo r8,g6,g6
ld {label}_entry[r9*4],r9
bx (r9)
{label}_entry:
"""
        bulk += "".join(f".long {label}_{i}\n" for i in range(16))
        bulk += label + ":\n"
        for i in range(16):
            bulk += f"""{label}_{i}:
shro {shift},r4,r8
ldob (g1)[r8*1],r8
ldos (g2)[r8*2],r8
stos r8,{320 * i or ""}(g6)
addo g3,r4,r4
"""
        s = (
            s[:start]
            + bulk
            + f"""lda 5120(g6),g6
cmpobne g6,r11,{label}
ret
"""
            + s[end:]
        )
    return s


def spans(s):
    # Every sample still occupies seven words. Enter a 32-sample block
    # at the remainder and compare to the unmodified destination + 2*n.
    label = "LR_DrawSpanLow_b5_pair_bulk"
    s = s.replace("and 15,r9,r9\naddo r9,g5,g5", "and 31,r9,r9\nlda (g0)[g5*2],r10")
    start = s.index(label + ":\n") + len(label) + 2
    end = s.index("lda 32(g0),g0", start)
    bulk = s[start:end]
    for i in reversed(range(16)):
        bulk = bulk.replace(f"stos r5,{i * 2 or ''}(g0)", f"stos r5,{i * 2 + 32}(g0)")
    return (s[:end] + bulk + s[end:]).replace(
        "lda 32(g0),g0\nsubo 16,g5,g5\ncmpobne 0,g5," + label,
        "lda 64(g0),g0\ncmpobne g0,r10," + label,
    )


def copy(s):
    # The aligned transfer is exactly 100 groups of 640 bytes. Reuse
    # the same path for the 84 groups that make up an opaque viewport.
    a = s.index("Ldoom_screen_copy_b10_quad:")
    b = s.index("Ldoom_screen_copy_b11:")
    return (
        s[:a]
        + """.globl _ir_copy_aligned
_ir_copy_aligned:
addo g0,g2,g2
Ldoom_screen_copy_b10_quad:
"""
        + "".join(
            f"ldq {i or ''}(g1),r12\nstq r12,{i or ''}(g0)\n" for i in range(0, 640, 16)
        )
        + """lda 640(g0),g0
lda 640(g1),g1
cmpobne g0,g2,Ldoom_screen_copy_b10_quad
ret
"""
        + s[b:]
    )


passes = {
    "views/R_DrawColumnLow.view.s": columns,
    "pairs/R_DrawSpanLow.pair.s": spans,
    "six/doom_screen_copy.six.s": copy,
    "views/R_RenderSegLoop.view.s": segments,
    "next/R_DrawPlanes.four.s": planes,
}


def generate(root, reuse=True):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for path in (*passes, "views/views.o"):
        require(sha(root / path) == pins[path], path)
    schedules = dict(passes)
    if not reuse:
        del schedules["next/R_DrawPlanes.four.s"]
        schedules["views/R_RenderSegLoop.view.s"] = advance
    return {
        Path(path).name.split(".")[0]: fn((root / path).read_text())
        for path, fn in schedules.items()
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "frames" / (name + ".frame.s")).write_text(code)
