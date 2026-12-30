"""Private Doom trial preserving the 160-pixel span and 52/44-row wall loops."""

from pathlib import Path
import re
import sys
from experiments.jt.icache.lower import walls, segments, rays
from experiments.jt.next.doom import run
from experiments.jt.sprint.lower import once, region


def posts(x):
    """Keep both callers independent. g1 already addresses the first texel."""
    p = x / "R_DrawMaskedColumn.s"
    s = p.read_text()
    for stem, reg in [("Lpost", "r14"), ("Lfast_post", "g8")]:
        s = once(
            s,
            f"lda _ir_pair_maps[{reg}*2],g2\nldl {stem}_len[g5*8],g0\naddo g6,g0,g6\nlda 3(r4),g0\nbx (g1)",
            f"ldl {stem}_len[g5*8],g2\naddo g6,g2,g6\nlda _ir_pair_maps[{reg}*2],g2\nbx (g3)",
        )
        for k in range(16):
            s = once(
                s,
                f".long {k * 320},{stem}_pixels_{k}\n",
                f".long {(k - 12) * 320},{stem}_pixels_{k}\n",
            )
            s = once(
                s,
                f"{stem}_pixels_{k}:\nshro 16,g4,g7\nldob (g0)[g7*1],g7\nldos (g2)[g7*2],g7\nstos g7,{-k * 320}(g6)",
                f"{stem}_pixels_{k}:\nshro 16,g4,g7\nldob (g1)[g7*1],g7\nldos (g2)[g7*2],g7\nstos g7,{(12 - k) * 320}(g6)",
            )
    p.write_text(s)


def spans(x):
    """Load only branch target and mask. Vertical spans retain their quad table."""
    p = x / "R_MapPlane.s"
    s = p.read_text()
    if s.count("ldq Lwidth[g5*16],r12\nbx (r13)") != 2:
        raise ValueError("unexpected span dispatches")
    s = s.replace("ldq Lwidth[g5*16],r12\nbx (r13)", "ldl Lwidth[g5*8],r12\nbx (r12)")
    s, n = re.subn(
        r"^\.long 0,(_ir_bulk\+\d+),64512,1$", r".long \1,64512", s, flags=re.M
    )
    if n != 161:
        raise ValueError("unexpected span dispatch table")
    p.write_text(s)
    p = x / "R_DrawSpanLow.s"
    s = p.read_text()
    a = s.index("_ir_bulk:\n")
    if s[a:].count("modify r14,g3,r5") != 160:
        raise ValueError("unexpected span mask")
    s = s[:a] + s[a:].replace("modify r14,g3,r5", "modify r13,g3,r5")
    s = once(s, "_ir_sparse_span:\nb LR_DrawSpanLow_b5_lit", "")
    s = once(
        s,
        "LR_DrawSpanLow_b5_lit:\nldconst",
        "_ir_sparse_span:\nLR_DrawSpanLow_b5_lit:\nldconst",
    )
    p.write_text(s)


def columns(x):
    """The repeat path needs r11. Six other dispatches consume only r8 through r10."""
    p = x / "R_DrawColumnLow.s"
    s = p.read_text()
    s, n = re.subn(
        r"^ldq ((?:Lunit_size|Llit_sizes|LR_DrawColumnLow_b5_pair_(?:normal|post)_sizes)[^\n]*,r8)$",
        r"ldt \1",
        s,
        flags=re.M,
    )
    if n != 6:
        raise ValueError("unexpected column dispatches")
    p.write_text(s)


def wall_setup(x):
    """Keep sidedef in r3 and linedef flags in r14 across the private scale calls."""
    p = x / "R_StoreWallRange.s"
    s = p.read_text()
    s = (
        once(s, "mov 0,r3\n", "")
        .replace("st r3,", "st r11,")
        .replace("subo r7,r11,g0", "subo r7,r11,g0\nmov 0,r11")
    )
    s = once(s, "ld 16(r15),g1\nst g1,_sidedef", "ld 16(r15),r3\nst r3,_sidedef")
    s = once(
        s,
        "ldis 16(g1),g2\nsetbit 8,g2,g2\nstos g2,16(g1)",
        "ldis 16(g1),r14\nsetbit 8,r14,r14\nstos r14,16(g1)",
    )

    # Two cold stores can use g7 until it is reassigned at b21.
    i = s.index("LR_StoreWallRange_b8:")
    j = s.index("LR_StoreWallRange_b20:")
    s = s[:i] + s[i:j].replace("r14", "g7") + s[j:]
    for reg, bit in [("g5", 3), ("g2", 4), ("g6", 4)]:
        s = once(
            s,
            f"ld _linedef,{reg}\nldos 16({reg}),{reg}\nbbs {bit},{reg},",
            f"bbs {bit},r14,",
        )
    for reg, cmd, off, dst in [
        ("g4", "ldis", 8, "g4"),
        ("g3", "ldis", 10, "g3"),
        ("g1", "ld", 4, "g3"),
        ("g3", "ldis", 12, "g5"),
        ("g1", "ld", 0, "g2"),
    ]:
        s = once(
            s,
            f"ld _sidedef,{reg}\n{cmd} {off or ''}({reg}),{dst}\n",
            f"{cmd} {off or ''}(r3),{dst}\n",
        )
    s = once(
        s,
        "ldos 12(g1),g1\ncmpobe 0,g1,LR_StoreWallRange_b50",
        "ldos 12(r3),g1\ncmpobe 0,g1,LR_StoreWallRange_b50",
    )
    s = once(s, "ld 0(r12),g1\nld 4(g3),g2", "ld 0(r12),g1\nld 4(r3),g2")
    s = once(s, "ld _curline,g1\nld 8(g1),g3", "ld 8(r15),g3")
    s = once(
        s,
        "ld (g1),g2\nld 4(g2),g3\nld 4(g1),g1",
        "ld (r15),g2\nld 4(g2),g3\nld 4(r15),g1",
    )

    # Publish the final rw_offset only. Neither arm calls out.
    a = s.index("LR_StoreWallRange_b51:")
    b = s.index("LR_StoreWallRange_b53:")
    s = s[:a] + s[a:b].replace("st g0,100(r12)\n", "") + s[b:]

    # The last opening is (right + 1) halfwords past the biased pointer.
    s = region(
        s,
        "ld _lastopening,g2\nld 60(r12),g1",
        "st g0,_lastopening",
        "ld _lastopening,g2\nshlo 1,r4,g3\nsubo g3,g2,g2\nst g2,96(r12)\nst g2,44(r8)\nlda 2(g2)[r5*2],g0\n",
    )
    s = s.replace("ld (g2),g4\nst g4,28(r8)", "st g4,28(r8)").replace(
        "ld 24(r8),g4\nor 2,g4,g4\nst g4,24(r8)\nld 4(g2),g4\nst g4,32(r8)",
        "st g4,32(r8)\nld 24(r8),g4\nor 2,g4,g4\nst g4,24(r8)",
    )
    p.write_text(s)


def sparse_offset(width):
    """Align the first store of a 32-pixel suffix to the requested left edge."""
    if not 1 <= width <= 160:
        raise ValueError(width)
    skip = -width % 32
    # g0 initially points 320 bytes before the exclusive right edge.
    return 320 - 2 * (width + skip), 28 * skip


def sparse_spans(x):
    """Use the two spare words of the wide shaded-span jump table for cold spans."""
    p = x / "R_DrawSpanLow.s"
    s = p.read_text()
    # The 32 groups must still be seven single-word instructions apiece.
    pixels = "LR_DrawSpanLow_b5_pair_bulk:"
    start = s.index(pixels + "\n") + len(pixels) + 1
    expected = "".join(
        "shro 4,g3,r4\nshro 26,g3,r5\nmodify r14,r4,r5\n"
        "ldob (g1)[r5*1],r5\nldos (g2)[r5*2],r5\n"
        f"addo g4,g3,g3\nstos r5,{2 * i or ''}(g0)\n"
        for i in range(32)
    )
    if not s.startswith(expected + "lda 64(g0),g0\n", start):
        raise ValueError("unexpected sparse span body")
    p.write_text(
        once(s, pixels, ".globl _ir_sparse_pixels\n_ir_sparse_pixels:\n" + pixels)
    )

    p = x / "R_MapPlane.s"
    s = region(
        p.read_text(),
        "Lrow_plain:",
        "Lrow_b7:",
        """Lrow_plain:
ldq Lwidth[g5*16],r12
lda 320(g0),r10
addo r12,g0,g0
ld _ir_flat_palette,r11
subo r11,g2,r11
lda _ir_pair_maps[r11*2],g2
mov g9,g1
ldconst 4032,r14
bx (r15)
""",
    )
    # r13 and r14 still serve the shaded loop. r12 and r15 are private
    # to the cold path. The old entry already checks for zero width.
    for width in range(1, 161):
        adjust, target = sparse_offset(width)
        common = f"_ir_bulk+{20 * (160 - width)},64512"
        s = once(
            s,
            f".long 0,{common},1\n",
            f".long {adjust},{common},_ir_sparse_pixels+{target}\n",
        )
    p.write_text(
        once(
            s,
            ".long 0,_ir_bulk+3200,64512,1\n",
            ".long 0,_ir_bulk+3200,64512,_ir_sparse_span\n",
        )
    )


def lower(src, out, variant):
    run(src, out)
    walls(out)
    segments(out)
    rays(out, False)
    posts(out)
    wall_setup(out)
    if variant == "live":
        spans(out)
        columns(out)
    elif variant == "sparse":
        sparse_spans(out)
    else:
        raise ValueError(variant)


if __name__ == "__main__":
    lower(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
