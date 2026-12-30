"""Private i960 late passes for the archived mixed Doom renderer."""

from pathlib import Path
import re
import sys

from experiments.jt.next.doom import run
from experiments.jt.sprint.lower import once, region

# Offsets in the pinned core's COMMON group. Validate against each final map.
FIELDS = {
    "_rw_midtexturemid": 0,
    "_worldtop": 4,
    "_markceiling": 8,
    "_topstep": 12,
    "_rw_toptexturemid": 16,
    "_pixlow": 20,
    "_rw_stopx": 24,
    "_worldbottom": 28,
    "_rw_bottomtexturemid": 32,
    "_bottomtexture": 36,
    "_maskedtexture": 40,
    "_rw_scale": 44,
    "_topfrac": 48,
    "_pixhighstep": 52,
    "_markfloor": 56,
    "_rw_x": 60,
    "_rw_scalestep": 64,
    "_bottomstep": 68,
    "_rw_normalangle": 72,
    "_rw_angle1": 76,
    "_worldhigh": 80,
    "_worldlow": 84,
    "_pixhigh": 88,
    "_rw_centerangle": 92,
    "_maskedtexturecol": 96,
    "_rw_offset": 100,
    "_toptexture": 104,
    "_walllights": 108,
    "_bottomfrac": 112,
    "_pixlowstep": 116,
    "_segtextured": 120,
    "_rw_distance": 124,
    "_midtexture": 128,
}


def layout(link):
    symbols = {
        k: int(a, 16)
        for a, k in re.findall(r"^\s*(0x\w+) +(_\w+)$", link.read_text(), re.M)
    }
    base = symbols["_rw_midtexturemid"]
    if base % 8 or any(symbols[k] != base + delta for k, delta in FIELDS.items()):
        raise ValueError("unexpected wall-field layout")
    return base


def relative(s, r):
    """Use one local as a base for short MEMA addressing."""
    assert not re.search(r"\b" + r + r"\b", s)

    def address(m):
        return f"{FIELDS[m[1]]}({r})" if m[1] in FIELDS else m[0]

    return re.sub(r"(_\w+)(?=,|$)", address, s, flags=re.M)


def walls(x):
    # Keep the right endpoint in r5 through the two plane checks.
    # Free r12 for the field base and move the center to r14.

    p = x / "R_StoreWallRange.s"
    s = p.read_text()
    s = s.replace("mov 3,r12\nst r12,", "mov 3,r14\nst r14,")
    a = s.index("ld _centeryfrac,r5")
    b = s.index("LR_StoreWallRange_b72:")
    s = s[:a] + s[a:b].replace("r5", "r14") + s[b:]
    s = s.replace("ld _rw_stopx,r8\nsubo 1,r8,r8\n", "").replace(
        "mov r8,g2\ncallx _R_CheckPlane", "mov r5,g2\ncallx _R_CheckPlane"
    )
    s = s.replace("ld _worldhigh,g0\nld _worldlow,g1", "ldl _worldhigh,g0").replace(
        "st g0,_worldhigh\nst g1,_worldlow", "stl g0,_worldhigh"
    )
    s = s.replace("ldconst 0x100,r14\nor r14,g2,g2", "setbit 8,g2,g2")
    s = s.replace(
        "ld _rw_toptexturemid,g2\nld _sidedef,g1\nld 4(g1),g3\naddo g3,g2,g2\nst g2,_rw_toptexturemid\nld _rw_bottomtexturemid,g2\nld 4(g1),g3",
        "ld _rw_toptexturemid,g2\nld _sidedef,g1\nld 4(g1),g3\naddo g3,g2,g2\nst g2,_rw_toptexturemid\nld _rw_bottomtexturemid,g2",
    )
    for i in [0, 1]:
        s = s.replace(
            f"mov r6,g0\nemul g0,g1,g2\nbbc 31,g0,LR_StoreWallRange_b0_mul{i}_sign0",
            f"emul r6,g1,g2\nbbc 31,r6,LR_StoreWallRange_b0_mul{i}_sign0",
        )
        s = s.replace(
            f"subo g0,g3,g3\nLR_StoreWallRange_b0_mul{i}_sign1:",
            f"subo r6,g3,g3\nLR_StoreWallRange_b0_mul{i}_sign1:",
        )
    s = relative(s, "r12").replace(
        "_R_StoreWallRange:\n", "_R_StoreWallRange:\nlda _rw_midtexturemid,r12\n"
    )
    s = finish_wall(s)
    p.write_text(reuse_seg(s))


def segments(x):
    p = x / "R_RenderSegLoop.s"
    s = p.read_text()
    a = s.index("Lframe_ready:")
    b = s.index("LR_RenderSegLoop_b0:")
    s = (
        s[:a]
        + "Lframe_ready:\nlda _rw_midtexturemid,r8\n"
        + relative(s[a + len("Lframe_ready:\n") : b], "r8")
        + s[b:]
    )
    a = s.index("LR_RenderSegLoop_b0:")
    b = s.index("LR_RenderSegLoop_b2:")
    s = s[:a] + "lda _rw_midtexturemid,r4\n" + relative(s[a:b], "r4") + s[b:]
    a = s.index("Lopaque_entry:")
    b = s.index("Lboth_entry:")
    s = (
        s[:a]
        + "Lopaque_entry:\nlda _rw_midtexturemid,r4\n"
        + relative(s[a + len("Lopaque_entry:\n") : b], "r4")
        + s[b:]
    )
    p.write_text(s)


def finish_wall(s):
    # Late wall fields after the final call. Keep current seg, flags, masked texture.
    s = region(
        s,
        "LR_StoreWallRange_b76:",
        "LR_StoreWallRange_b91:",
        """LR_StoreWallRange_b76:
callx _R_RenderSegLoop
ld _ds_p,r8
ld 24(r8),r10
ld _maskedtexture,r11
cmpobne 0,r11,Lcopy_above
bbc 1,r10,Lcheck_below
Lcopy_above:
ld 36(r8),g0
cmpobne 0,g0,Lcheck_below
ld _lastopening,g0
shlo 1,r4,g2
subo g2,g0,g2
st g2,36(r8)
lda 2(g2)[r5*2],g0
st g0,_lastopening
mov r4,g0
Labove:
ldos _ceilingclip[g0*2],g3
stos g3,(g2)[g0*2]
cmpinco r5,g0,g0
bg Labove
Lcheck_below:
cmpobne 0,r11,Lcopy_below
bbc 0,r10,Lwr_done
Lcopy_below:
ld 40(r8),g0
cmpobne 0,g0,Lwr_tags
ld _lastopening,g0
shlo 1,r4,g2
subo g2,g0,g2
st g2,40(r8)
lda 2(g2)[r5*2],g0
st g0,_lastopening
mov r4,g0
Lbelow:
ldos _floorclip[g0*2],g3
stos g3,(g2)[g0*2]
cmpinco r5,g0,g0
bg Lbelow
Lwr_tags:
cmpobe 0,r11,Lwr_done
bbs 1,r10,Lwr_bottom
st r9,32(r8)
Lwr_bottom:
bbs 0,r10,Lwr_both
ldconst 0x7fffffff,g2
st g2,28(r8)
Lwr_both:
or 3,r10,g1
st g1,24(r8)
Lwr_done:
lda 48(r8),g0
st g0,_ds_p
ret
""",
    )
    return once(s, "ld _maskedtexture,r11", f"ld {FIELDS['_maskedtexture']}(r12),r11")


def reuse_seg(s):
    # r8 and r15 survive distance and scale calls in the local window.
    # Stop at b67 where both registers are reassigned for projection.
    a = s.index("ld _ds_p,g0")
    b = s.index("LR_StoreWallRange_b67:")
    front = (
        s[a:b]
        .replace("ld _ds_p,g0\n", "")
        .replace("ld _ds_p,g1\n", "")
        .replace(
            "cmpobe g0,g1,LR_StoreWallRange_b91", "cmpobe r8,g1,LR_StoreWallRange_b91"
        )
    )
    front = (
        front.replace("ld _curline,g0", "ld _curline,r15")
        .replace("ld 16(g0),g1", "ld 16(r15),g1")
        .replace("ld 20(g0),g1", "ld 20(r15),g1")
        .replace("ld 12(g0),g1", "ld 12(r15),g1")
        .replace("ld (g0),g1\nld (g1),g0", "ld (r15),g1\nld (g1),g0")
        .replace("ld _curline,g1\nst g1,(g0)", "st r15,(r8)")
    )
    front = (
        front.replace("st r4,4(g0)\nst r5,8(g0)", "st r4,4(r8)\nst r5,8(r8)")
        .replace("st g0,12(g1)", "st g0,12(r8)")
        .replace("st g0,16(g1)", "st g0,16(r8)")
    )
    for off in [24, 28, 32, 36, 40, 44]:
        front = front.replace(f",{off}(g0)\n", f",{off}(r8)\n").replace(
            f"ld {off}(g0),", f"ld {off}(r8),"
        )
    s = s[:a] + "ld _ds_p,r8\n" + front + s[b:]
    s = once(s, "ld _ds_p,g1\nst g0,16(g1)", "st g0,16(r8)")
    s = once(s, "st g0,20(g1)", "st g0,20(r8)")
    s = once(s, "ld (g2),g4\nst g4,28(g0)", "ld (g2),g4\nst g4,28(r8)")
    s = (
        s.replace("st r13,24(g0)", "st r13,24(r8)")
        .replace("ld 24(g0),g4", "ld 24(r8),g4")
        .replace("st g4,24(g0)", "st g4,24(r8)")
        .replace("st g4,32(g0)", "st g4,32(r8)")
    )
    return s


def sprite(x):
    # Keep the scalar fallback. The two optimized callers share a single
    # clipping and drawing loop, using the same private global registers.

    p = x / "R_DrawMaskedColumn.s"
    s = p.read_text()
    s = region(
        s,
        "mov g0,r4\nld _dc_texturemid,r5",
        "Lmask_old:",
        """movq g8,r4
movl g12,r8
mov r14,g8
mov r12,g9
ld _dc_texturemid,g10
ld _sprtopscreen,g11
subo 1,g11,g11
ld _spryscale,g12
ld _centery,g13
mov r3,g1
callx Lsprite_active
movq r4,g8
movl r8,g12
Lmask_done:
ret
""",
    )
    s = region(s, "Lpost_len:", "Lsprite_column:", "")
    s = once(
        s,
        "cmpobe g2,r11,Lsprite_empty\n",
        "cmpobe g2,r11,Lsprite_empty\nLsprite_active:\nldconst 255,r11\n",
    )
    # Post table, use positive offsets. Save four bytes per short store.
    for k in range(16):
        s = once(
            s,
            f".long {k * 320},Lfast_post_pixels_{k}\n",
            f".long {(k - 12) * 320},Lfast_post_pixels_{k}\n",
        )
        s = once(s, f"stos g7,{-k * 320}(g6)\n", f"stos g7,{(12 - k) * 320}(g6)\n")
    p.write_text(s)


def spans(x):
    # Rare unshaded spans use eight pixels per group instead of 32.

    p = x / "R_DrawSpanLow.s"
    s = p.read_text()
    a = s.index("LR_DrawSpanLow_b5_lit:")
    b = s.index("LR_DrawSpanLow_b5_pair_bulk:")
    s = s[:a] + s[a:b].replace("and 31,r9,r9", "and 7,r9,r9") + s[b:]
    a = s.index("stos r5,14(g0)\n", b)
    b = s.index("cmpobne g0,r10,LR_DrawSpanLow_b5_pair_bulk", a)
    p.write_text(s[:a] + "stos r5,14(g0)\nlda 16(g0),g0\n" + s[b:])
    # Share the last 80 pixels. Wider spans first execute a partial
    # strip, then advance by 160 bytes for one whole strip.
    p = x / "R_DrawSpanLow.s"
    s = p.read_text()
    end = s.index("addo g4,g3,g3\nstos r5,158(g0)\n", s.index("_ir_bulk:\n"))
    p.write_text(
        s[:end]
        + """stos r5,158(g0)
cmpobe 0,r15,Lspan_done
addo g4,g3,g3
subo 1,r15,r15
lda 160(g0),g0
b _ir_bulk
Lspan_done:
ret
"""
    )
    p = x / "R_MapPlane.s"
    s = once(p.read_text(), "lda -320(g0)[g14*2],g0", "lda -160(g0)[g14*2],g0")
    table = "Lwidth:\n"
    for i in range(161):
        target = f"_ir_bulk+{20 * ((-i) % 80)}"
        if i <= 80:
            table += f".long 0,{target},64512,{0 if i else -1}\n"
        else:
            table += f".long {target},Lspan_wide,64512,1\n"
    s = region(
        s, "Lwidth:", "Lray_miss:", table + "Lspan_wide:\nlda -160(g0),g0\nbx (r12)\n"
    )
    s = once(s, "Lrow_plain:\nlda 320(g0),g0", "Lrow_plain:\nlda 160(g0),g0")
    for i in range(161):
        off = (-i) % 32
        row = f",Lvertical_loop+{16 * off},64512,{(i + off) // 32}\n"
        s = once(
            s,
            f".long {320 - 2 * (i + off)}" + row,
            f".long {160 - 2 * (i + off)}" + row,
        )
    p.write_text(s)


def rays(x, local):
    # Empty rays have a zero distance word. Give those entries a tag
    # different from the active view, moving it only on a collision.
    # Valid cached rays have distance in [65536, 131071] before flags.
    p = x / "R_DrawPlanes.s"
    s = p.read_text()
    branch = (
        "cmpobne g13,r4,Lray_tags_ready\nb Lfix_empty"
        if local
        else "cmpobe g13,r4,Lfix_empty"
    )
    s = once(
        s,
        "ld _viewangle,g13\nmovq g8,r12",
        f"""ld _viewangle,g13
ld _empty_tag,r4
{branch}
Lray_tags_ready:
movq g8,r12""",
    )
    p.write_text(
        s
        + """
Lfix_empty:
not g13,r6
st r6,_empty_tag
lda _ir_rays,r4
lda 2560(r4),r5
Ltag_loop:
ld 4(r4),r7
cmpobne 0,r7,Ltag_next
st r6,(r4)
Ltag_next:
addo 16,r4,r4
cmpobne r4,r5,Ltag_loop
b Lray_tags_ready
.comm _empty_tag,4,2
"""
    )
    p = x / "R_MapPlane.s"
    p.write_text(once(p.read_text(), "cmpobe 0,r9,Lray_miss\n", ""))


def fall_through(x):
    # Preserve dc_texturemid in g0 on the clipped path. Short posts access g1 directly.
    p = x / "R_DrawMaskedColumn.s"
    s = p.read_text()
    s = once(s, "Lsprite_active:\nldconst 255,r11\n", "Lsprite_common:\n")
    s = once(
        s,
        "Lsprite_empty:\nret",
        "Lsprite_active:\nldconst 255,r11\nb Lsprite_common\nLsprite_empty:\nret",
    )
    s = once(
        s,
        "ldl Lfast_post_len[g5*8],g0\naddo g6,g0,g6\nlda 3(r4),g0\nbx (g1)",
        "ldl Lfast_post_len[g5*8],r6\naddo g6,r6,g6\nbx (r7)",
    )
    s = s.replace("ldob (g0)[g7*1],g7", "ldob (g1)[g7*1],g7")
    p.write_text(s)
    for file, labels in [
        ("R_DrawSpanLow", ["Lspan"]),
        ("R_DrawColumnLow", ["Llit_loop", "LR_DrawColumnLow_b5_pair_normal_loop"]),
    ]:
        p = x / (file + ".s")
        s = p.read_text()
        for label in labels:
            r = "r15" if label == "Lspan" else "r10"
            s = once(
                s,
                f"cmpobe 0,{r},{label}_done\n",
                f"cmpobne 0,{r},{label}_again\nret\n{label}_again:\n",
            )
            s = once(s, f"{label}_done:\nret\n", "")
        p.write_text(s)


def lower(src, out, variant):
    if variant not in ("local", "tag", "fall"):
        raise ValueError(variant)
    run(src, out, lit_rows=36, raw_rows=32)
    sprite(out)
    walls(out)
    segments(out)
    spans(out)
    rays(out, variant == "local")
    if variant == "fall":
        fall_through(out)
    if variant == "local":
        # Only non-exported targets inside the same translation unit.
        for p in out.glob("*.s"):
            p.write_text(re.sub(r"^callx (?=L)", "call ", p.read_text(), flags=re.M))


if __name__ == "__main__":
    lower(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
