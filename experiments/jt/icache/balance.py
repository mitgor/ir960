"""Private low-detail span dispatch and wall silhouettes for the pinned engine."""

from pathlib import Path
import sys
from experiments.jt.icache.lower import rays, segments, spans, walls
from experiments.jt.icache.live import posts, wall_setup
from experiments.jt.next.doom import run
from experiments.jt.sprint.lower import once, region


def dispatch(width):
    """Both loops skip the same prefix, with 4 or 7 instructions per pixel."""
    if not 1 <= width <= 160:
        raise ValueError(width)
    skip = -width % 8
    return 160 - 2 * (width + skip), 16 * skip, 28 * skip


def share_table(x):
    # The 80-pixel shaded path uses its own table. The other paths share
    # a right edge, an eight-pixel group and a 16-byte entry per width.
    p = x / "R_DrawSpanLow.s"
    s = once(
        p.read_text(),
        "LR_DrawSpanLow_b5_pair_bulk:\nshro",
        ".globl _ir_sparse_pixels\n_ir_sparse_pixels:\nLR_DrawSpanLow_b5_pair_bulk:\nshro",
    )
    p.write_text(s)
    p = x / "R_MapPlane.s"
    s = p.read_text()
    s = region(
        s,
        "Lrow_plain:",
        "Lrow_b7:",
        """Lrow_plain:
ldq Lvertical_width[g5*16],r12
lda 160(g0),r10
addo r12,g0,g0
ld _ir_flat_palette,r11
subo r11,g2,r11
lda _ir_pair_maps[r11*2],g2
mov g9,g1
ldconst 4032,r14
bx (r15)
""",
    )
    # r10 holds the exclusive destination end, freeing r15 for the
    # unshaded entry point. Shaded vertical spans still load r14 as mask.
    s = once(
        s,
        "ldq Lvertical_width[g5*16],r12\naddo",
        "ldq Lvertical_width[g5*16],r12\nlda 160(g0),r10\naddo",
    )
    table = "Lvertical_width:\n.long 160,Lvertical_loop,64512,_ir_sparse_span\n"
    for width in range(1, 161):
        offset, vertical, plain = dispatch(width)
        table += f".long {offset},Lvertical_loop+{vertical},64512,_ir_sparse_pixels+{plain}\n"
    s = region(s, "Lvertical_width:", "Lvertical_loop:", table)
    pos = s.index("stos r5,14(g0)\n", s.index("Lvertical_loop:\n"))
    s = s[:pos] + "stos r5,14(g0)\nlda 16(g0),g0\ncmpobne g0,r10,Lvertical_loop\nret\n"
    p.write_text(s)


def silhouette(x):
    # The private two-sided wall path has no calls up to b20. Accumulate
    # flags in g0. Keep front/back floors in g7/g6, ceilings in g4/g5.
    # g7 becomes scratch after comparing the back ceiling to the front floor.
    p = x / "R_StoreWallRange.s"
    s = p.read_text()
    s = once(
        s,
        "ld (g2),g0\nsubo g1,g0,g0\nst g0,28(r12)",
        "ld (g2),g7\nsubo g1,g7,g0\nst g0,28(r12)",
    )
    s = region(
        s,
        "LR_StoreWallRange_b8:",
        "ldis 10(g2),g4",
        """LR_StoreWallRange_b8:
st r11,40(r8)
st r11,36(r8)
mov 0,g0
ld (g3),g6
cmpibg g7,g6,LR_StoreWallRange_b11
cmpible g6,g1,LR_StoreWallRange_b12
mov 1,g0
st r10,28(r8)
LR_StoreWallRange_b12:
ld 4(g2),g4
ld 4(g3),g5
cmpibl g4,g5,LR_StoreWallRange_b15
cmpibge g5,g1,LR_StoreWallRange_b16
or 2,g0,g0
st r9,32(r8)
LR_StoreWallRange_b16:
cmpibg g5,g7,LR_StoreWallRange_b18
lda _negonearray,g7
st g7,40(r8)
st r10,28(r8)
or 1,g0,g0
LR_StoreWallRange_b18:
cmpibl g6,g4,LR_StoreWallRange_b20
lda _screenheightarray,g7
st g7,36(r8)
st r9,32(r8)
or 2,g0,g0
LR_StoreWallRange_b20:
st g0,24(r8)
subo g1,g5,g5
st g5,80(r12)
subo g1,g6,g4
st g4,84(r12)
""",
    )
    s = region(
        s,
        "LR_StoreWallRange_b11:",
        "LR_StoreWallRange_b27:",
        """LR_StoreWallRange_b11:
mov 1,g0
st g7,28(r8)
b LR_StoreWallRange_b12
LR_StoreWallRange_b15:
st g4,32(r8)
or 2,g0,g0
b LR_StoreWallRange_b16
""",
    )
    p.write_text(s)


def lower(src, out):
    run(src, out, lit_rows=28, raw_rows=28)
    walls(out)
    segments(out)
    rays(out, False)
    posts(out)
    wall_setup(out)
    spans(out)
    share_table(out)
    silhouette(out)


if __name__ == "__main__":
    lower(Path(sys.argv[1]), Path(sys.argv[2]))
