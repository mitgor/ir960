"""Column and patch drawing."""

TEXELS = 2560
LIT = 2560
P = "LR_DrawColumnLow_b5_pair"


def columns(s):
    s = s.replace("_ir_lit,819200", f"_ir_lit,{256 * LIT}").replace(
        "ldconst 3200,r5", f"ldconst {LIT},r5"
    )
    a = s.index("_ir_tier:")
    b = s.index("Ltier_empty:", a)
    z = s[a:b].replace("ldconst 320,r14\n", "")
    # A full bank rejects new columns only. Preserve existing
    # entries by leaving their metadata and source pointers intact.
    s = s[:a] + z + s[b:]
    s = s.replace("movl 0,r10\nstl r10,8(r15)\nb Ltier_raw", "b Ltier_raw")
    return stretch(tier(admit(s)))


def segments(s):
    # Marked floor and ceiling spans must be nonempty. Test before
    # clamping the other end, since fully clipped columns are common.
    for prefix in ("Lboth", "Lopaque", "LR_RenderSegLoop_b0_flat"):
        a = s.index(prefix + "_b2:")
        b = s.index(prefix + "_b5:", a)
        end = prefix + ("_b8" if "flat" in prefix else "_b10")
        c = s.index(end + ":", b)
        x = s[a:b].replace(
            "cmpobe 0,g6," + prefix + "_b5",
            "cmpobe 0,g6," + prefix + "_b5\ncmpible r6,g1," + prefix + "_b5",
        )
        y = (
            s[b:c]
            .replace(
                "cmpobe 0,g7," + end,
                "cmpobe 0,g7," + end + "\nsubo 1,g4,g4\ncmpibge r5,g4," + end,
            )
            .replace("addo 1,r5,g2\nsubo 1,g4,g4", "addo 1,r5,g2")
        )
        s = s[:a] + x + y + s[c:]
    return split(s)


def masked(s):
    # Empty masked columns need no setup. Round the upper edge up by
    # biasing the origin once and derive the lower edge from that bias.
    a = s.index("_R_DrawMaskedColumn:")
    b = s.index("Lmask_old:", a)
    z = s[a:b].replace("ldconst 255,r11\nldob (r4),g2\ncmpobe g2,r11,Lmask_done\n", "")
    z = (
        z.replace(
            "ld _ir_wall_live,g1",
            "ldconst 255,r11\nldob (g0),g2\ncmpobe g2,r11,Lmask_done\nld _ir_wall_live,g1",
        )
        .replace("ld _colfunc,g2", "ld _colfunc,g4")
        .replace("cmpobne g2,g3,Lmask_old", "cmpobne g4,g3,Lmask_old")
    )
    z = z.replace("ldconst 65535,r10", "ldconst 65536,r10\nsubo 1,r6,r6")
    z = z.replace("subo 1,g4,g4\n", "")
    return posts(s[:a] + z + s[b:])


def patch(s):
    # Enter the vertical copy at the first required store. Post lengths
    # are bytes and the source of the following post stays in g4.
    a = s.index("addo 3,g4,g7")
    b = s.index("LV_DrawPatch_b19:", a)
    return (
        s[:a]
        + """lda 4(g4)[g5*1],g4
ldl Lpatch_len[g5*8],r6
addo r6,g6,g6
bx (r7)
.align 3
Lpatch_len:
"""
        + "".join(f".long {i * 320},Lpatch_{i}\n" for i in range(256))
        + "".join(
            f"Lpatch_{i}:\nldob {-i - 1}(g4),r5\nstob r5,{-i * 320}(g6)\n"
            for i in range(255, 0, -1)
        )
        + """Lpatch_0:
ldob (g4),g5
cmpobne g5,r9,LV_DrawPatch_b11
"""
        + s[b:]
    )


def store(s):
    # The renderer owns two disjoint short arrays here. Use scaled
    # halfword indices directly, even on a 2 mod 4 destination.
    for block, src, slot in ((79, "ceilingclip", 36), (83, "floorclip", 40)):
        a = s.index(f"LR_StoreWallRange_b{block}:")
        b = s.index(f"LR_StoreWallRange_b{block + 1}:", a)
        s = (
            s[:a]
            + f"""LR_StoreWallRange_b{block}:
ld _lastopening,g0
ld _rw_stopx,g1
shlo 1,r4,g2
subo g2,g0,g2
ld _ds_p,g3
st g2,{slot}(g3)
lda (g2)[g1*2],g0
st g0,_lastopening
mov r4,g0
Lclip{block}:
ldos _{src}[g0*2],g3
stos g3,(g2)[g0*2]
addo 1,g0,g0
cmpobl g0,g1,Lclip{block}
"""
            + s[b:]
        )
    return ranges(s)


def admit(s):
    import json
    from pathlib import Path

    masks = json.loads(Path(__file__).with_name("lights.json").read_text())
    # One bit per light. Rotate it once for the absolute palette address
    # so a hit and a cold miss use the same shifted light pointer.
    table = [".align 4", "Lhot_textures:"]
    for i in range(2048):
        if str(i) in masks:
            table.append(f".long Lhot_{i},{len(masks[str(i)])}")
        else:
            table.append(".long 0,0")
    for key, words in masks.items():
        table.extend([f"Lhot_{key}:", ".long " + ",".join(map(str, words))])
    s = s.replace(
        "mov 0,r11\nLtier_save:",
        """ldl Lhot_textures[g0*8],r4
cmpobe 0,r4,Lhot_fallback
ld _ir_tex+4[g0*8],r13
subo r13,r15,r13
shro 4,r13,r13
cmpobge r13,r5,Lhot_fallback
mov r13,r5
ld (r4)[r5*4],r4
shro 1,r11,r11
rotate r11,r4,r11
b Ltier_save
Lhot_fallback:
mov 0,r11
Ltier_save:""",
    )
    s = s.replace(
        "shro 8,g6,r11\nldos (r10)[r11*2],g1\nldconst 640,r4\ncmpoble g1,r4,Ltier_train",
        """shro 8,g6,r5
bbc r5,r11,Ltier_fast_raw
ldos (r10)[r5*2],g1
cmpobe 0,g1,Ltier_hint""",
    )
    s = s.replace(
        "Ltier_train:",
        """Ltier_hint:
mov r5,r11
b Ltier_build
Ltier_fast_raw:""",
    )
    a = s.index("Ltier_fast_raw:")
    b = s.index("mov r12,g1", a)
    s = s[:a] + "Ltier_fast_raw:\n" + s[b:]
    return s + "\n".join(table) + "\n"


def tier(s):
    a = s.index("_ir_tier:")
    b = s.index("Ltier_empty:", a)
    # A zero light mask also covers unusable columns, including short
    # final lumps. No second pointer check is needed before the lookup.
    z = s[a:b].replace("cmpobe 0,r10,Ltier_raw\n", "")
    # Fold the sample setup directly into the two normal dispatches.
    for name in ("Llit", P + "_normal"):
        u = s.index(name + ":\nshlo 9,r4,r4")
        v = s.index(".align 4", u)
        code = s[u + len(name) + 2 : v].replace("shlo 9,g3,g3", "shlo 9,g7,g3")
        z = z.replace("b " + name + "\n", code)
    z = z.replace("mov g7,g3\naddo 1,r3,g5\nshlo", "addo 1,r3,g5\nshlo")
    return compact(s[:a] + z + s[b:])


def posts(s):
    # Dispatch small, nonmagnified posts inside the clipping loop.
    # A full check of the first and last samples still guards the loads.
    a = s.index("mov r12,g3\nmov r13,g2")
    b = s.index("Lmask_next:", a)
    z = """cmpoble 16,g5,Lpost_call
ldconst 11264,g2
cmpoble r12,g2,Lpost_call
bbs 31,g4,Lpost_call
mulo r12,g5,g2
addo g4,g2,g2
shro 16,g2,g2
cmpobge g2,r13,Lpost_call
lda _ir_pair_maps[r14*2],g2
ldl Lpost_len[g5*8],g0
addo g6,g0,g6
lda 3(r4),g0
bx (g1)
Lpost_call:
""" + s[a:b]
    table = ".align 4\nLpost_len:\n" + "".join(
        f".long {i * 320},Lpost_pixels_{i}\n" for i in range(16)
    )
    # Write forward using displacements relative to the last row.
    code = "".join(
        f"""Lpost_pixels_{i}:
shro 16,g4,g7
ldob (g0)[g7*1],g7
ldos (g2)[g7*2],g7
stos g7,{-i * 320}(g6)
addo r12,g4,g4
"""
        for i in range(15, -1, -1)
    )
    return s[:a] + z + s[b:] + table + code + "b Lmask_next\n"


def ranges(s):
    # The clamped octant angle in r7 survives both scale calls.
    a = s.index("LR_StoreWallRange_b51:")
    b = s.index("ld _finesine", a)
    s = s[:a] + "LR_StoreWallRange_b51:\nshro 19,r7,g0\n" + s[b:]
    # Keep top and bottom in registers across the fixed products.
    a = s.index("LR_StoreWallRange_b67:")
    b = s.index("ld _backsector,g0", a)
    middle = s[a:b].replace(
        "st g0,_worldbottom", "st g0,_worldbottom\nmov g0,r7\nmov g1,r6"
    )
    middle = middle.replace(
        "ld _worldtop,g0\nld _rw_scale,g1", "mov r6,g0\nld _rw_scale,g1"
    )
    middle = middle.replace("ld _centeryfrac,r5\nld _worldbottom,g0", "mov r7,g0")
    return s[:a] + middle + s[b:]


def split(s):
    # Carry the vertical center through the tier calls.
    s = s.replace(
        "movq g8,r12\nmov g12,r11\nmov g0,g8\nld _rw_centerangle,g9",
        "movq g8,r12\nmovl g12,r10\nld _centery,g13\nmov g0,g8\nld _rw_centerangle,g9",
        1,
    )
    s = s.replace("movq r12,g8\nmov r11,g12", "movq r12,g8\nmovl r10,g12", 2)
    # Right and left walls share the same scale cap. Carry the clamp
    # value in r7 in the opaque loop.
    a = s.index("Lopaque_b2:")
    b = s.index("Lboth_entry:", a)
    z = (
        s[a:b]
        .replace("ldconst 48,g0\ncmpobl g1,g0", "cmpoble g1,r7")
        .replace("ldconst 47,g1", "mov r7,g1")
    )
    s = s[:a] + "ldconst 47,r7\n" + z + s[b:]
    # A missing ceiling/floor still has to publish the final fractions.
    # Skip its per-column work completely in an untextured segment.
    a = s.index("LR_RenderSegLoop_b0_flat_b2:")
    b = s.index("LR_RenderSegLoop_b0_flat_b27:", a)
    c = s.index("LR_RenderSegLoop_b2:", b)
    z = s[a:b]
    z = (
        z.replace(
            "LR_RenderSegLoop_b0_flat_b2:\n",
            "LR_RenderSegLoop_b0_flat_b2:\ncmpobe 0,g6,Lonly_floor\ncmpobe 0,g7,Lonly_ceiling\n",
        )
        .replace("cmpobe 0,g6,LR_RenderSegLoop_b0_flat_b5\n", "")
        .replace("cmpobe 0,g7,LR_RenderSegLoop_b0_flat_b8\n", "")
        .replace("cmpobe 0,g6,LR_RenderSegLoop_b0_flat_b9_floor\n", "")
        .replace("cmpobe 0,g7,LR_RenderSegLoop_b0_flat_b27\n", "")
    )
    only = """Lonly_floor:
cmpobe 0,g7,LR_RenderSegLoop_b0_flat_b27
ldis _floorclip[r8*2],g4
shri 12,r10,r5
cmpibge r5,g4,LR_RenderSegLoop_b0_flat_b27
addo 1,r5,g2
stos g2,_floorclip[r8*2]
subo 1,g4,g4
cmpibg g2,g4,LR_RenderSegLoop_b0_flat_b27
ldis _ceilingclip[r8*2],g1
cmpibg g2,g1,Lonly_floor_ok
addo 1,g1,g2
cmpibg g2,g4,LR_RenderSegLoop_b0_flat_b27
Lonly_floor_ok:
ld _floorplane,g3
stob g2,21(g3)[r8*1]
stob g4,343(g3)[r8*1]
b LR_RenderSegLoop_b0_flat_b27
Lonly_ceiling:
ldis _ceilingclip[r8*2],g1
lda 4095(r15),g2
shri 12,g2,g2
subo 1,g2,g2
cmpible g2,g1,LR_RenderSegLoop_b0_flat_b27
stos g2,_ceilingclip[r8*2]
ldis _floorclip[r8*2],g4
cmpibl g2,g4,Lonly_ceiling_ok
subo 1,g4,g2
cmpible g2,g1,LR_RenderSegLoop_b0_flat_b27
Lonly_ceiling_ok:
addo 1,g1,g1
ld _ceilingplane,g3
stob g1,21(g3)[r8*1]
stob g2,343(g3)[r8*1]
b LR_RenderSegLoop_b0_flat_b27
"""
    return (s[:a] + z + s[b:c] + only + s[c:]).replace(
        "callx _ir_tier", "callx _ir_centered"
    )


def compact(s):
    # Preserve the exported tier entry for direct probes.
    s = s.replace(
        "_ir_tier:\n",
        "_ir_tier:\nmov g13,r4\nld _centery,g13\ncallx _ir_centered\nmov r4,g13\nret\n.globl _ir_centered\n_ir_centered:\n",
    )
    a = s.index("_ir_centered:")
    b = s.index("Ltier_empty:", a)
    z = (
        s[a:b]
        .replace("ld _centery,g0\nsubo g0,g3,g0", "subo g13,g3,g0")
        .replace(
            "mov g7,g3\nlda _ir_pair_maps[r11*2],g2\naddo 1,r3,g5\nshlo",
            "lda _ir_pair_maps[r11*2],g2\naddo 1,r3,g5\nshlo",
        )
    )
    return s[:a] + z + s[b:]


def stretch(s):
    # Larger blocks for opaque walls. Keep short masked posts compact.
    for name in ("Llit", P + "_normal"):
        a = s.index(name + "_sizes:")
        b = s.index("ret\n", a)
        group = 32
        table = (
            name
            + "_sizes:\n"
            + "".join(
                f".long {-320 * (-i % group)},{name}_loop_{-i % group},{320 * i},0\n"
                for i in range(201)
            )
        )
        body = name + "_loop:\n"
        for i in range(group):
            body += f"{name}_loop_{i}:\nshro 25,r4,r8\n"
            if name == "Llit":
                body += "ldos (g1)[r8*2],r8\n"
            else:
                body += "ldob (g1)[r8*1],r8\nldos (g2)[r8*2],r8\n"
            body += f"stos r8,{320 * i}(g6)\naddo g3,r4,r4\n"
        body += f"lda {320 * group}(g6),g6\ncmpobne g6,r11,{name}_loop\n"
        s = s[:a] + table + body + s[b:]
    return s
