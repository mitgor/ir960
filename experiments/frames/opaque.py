"""One-entry opaque viewport cache for the pinned low-detail v20 engine.

Only opaque wall drawing is deferred. Geometry, visibility, clipping, masked
walls, sprites, the weapon, game logic and presentation still run per frame.
Mode 0 draws immediately, 1 draws and records, 2 compares a deferred prefix.
A miss drains that prefix in order using texture IDs, never stale WAD pointers.
"""

from validate import require

CAMERA = "viewx viewy viewangle viewz extralight fixedcolormap levelstarttic gameepisode gamemap colormaps centery projection skyflatnum skytexture skytexturemid pspriteiscale firstflat I_VideoBuffer".split()
FIELDS = "dc_x dc_yl dc_yh dc_iscale dc_texturemid dc_colormap".split()
LIMIT = 512
PLANES = 96


def begin():
    # Only begin recording on the second stationary frame. A first
    # frame or new camera stores a key and runs the normal draw path.
    s = """Lframe_begin:
ld _framecount,g0
st g0,_ir_epoch
mov 0,g1
st g1,_ir_mode
st g1,_ir_used
ld _ir_valid,g2
st g1,_ir_valid
ld _ir_seen,g3
st g1,_ir_seen
"""
    for name, value in dict(
        viewwidth=160,
        viewheight=168,
        detailshift=1,
        viewwindowx=0,
        viewwindowy=0,
        dc_postlength=0,
    ).items():
        s += f"ld _{name},g0\nldconst {value},g1\ncmpobne g0,g1,Lframe_return\n"
    s += """ld _I_VideoBuffer,g0
cmpobe 0,g0,Lframe_return
and 15,g0,g1
cmpobne 0,g1,Lframe_return
ld _ylookup,g1
cmpobne g0,g1,Lframe_return
ld _colfunc,g0
lda _R_DrawColumnLow,g1
cmpobne g0,g1,Lframe_return
ld _spanfunc,g0
lda _R_DrawSpanLow,g1
cmpobne g0,g1,Lframe_return
mov 1,g1
st g1,_ir_seen
lda _ir_camera,r4
cmpobe 0,g3,Lframe_changed
"""
    for i, k in enumerate(CAMERA):
        s += f"ld _{k},g0\nld {4 * i}(r4),g1\ncmpobne g0,g1,Lframe_changed\n"
    s += """addo 1,g2,g2
st g2,_ir_mode
cmpobne 1,g2,Lframe_return
movq 0,r4
lda _ir_area,g0
ldconst 640,g1
Lframe_clear:
subo 16,g1,g1
stq r4,(g0)[g1*1]
cmpobne 0,g1,Lframe_clear
ret
Lframe_changed:
"""
    for i, k in enumerate(CAMERA):
        s += f"ld _{k},g0\nst g0,{4 * i}(r4)\n"
    return s + "Lframe_return:\nret\n"


def walls():
    # A record holds the actual texture, its unwrapped column and six
    # arguments used by R_DrawColumnLow. Do not retain decoded pointers.
    s = f"""Lframe_wall:
ld _ir_used,r4
ldconst {LIMIT},r5
cmpobge r4,r5,Lframe_miss
shlo 5,r4,r5
lda _ir_commands(r5),r5
cmpobe 1,g2,Lframe_save
ld _ir_count,r6
cmpobge r4,r6,Lframe_miss
ld (r5),g3
cmpobne g0,g3,Lframe_miss
ld 4(r5),g3
cmpobne g1,g3,Lframe_miss
"""
    for i, k in enumerate(FIELDS):
        s += f"ld _{k},g2\nld {8 + i * 4}(r5),g3\ncmpobne g2,g3,Lframe_miss\n"
    s += """addo 1,r4,r4
st r4,_ir_used
ret
Lframe_save:
ld _dc_x,g2
ldconst 160,g3
cmpobge g2,g3,Lframe_miss
ld _dc_yh,g3
ld _dc_yl,g4
cmpibl g3,g4,Lframe_empty
subo g4,g3,g3
addo 1,g3,g3
ld _ir_area[g2*4],g4
addo g4,g3,g4
st g4,_ir_area[g2*4]
Lframe_empty:
stl g0,(r5)
"""
    for i, k in enumerate(FIELDS):
        s += f"ld _{k},g2\nst g2,{8 + i * 4}(r5)\n"
    s += """addo 1,r4,r4
st r4,_ir_used
b Lframe_draw
Lframe_miss:
ld _ir_mode,g2
mov 0,g3
st g3,_ir_mode
cmpobne 2,g2,Lframe_draw
movl g0,r4
"""
    for i, k in enumerate(FIELDS):
        s += f"ld _{k},r{6 + i}\n"
    s += "callx _ir_flush\nmovl r4,g0\n"
    for i, k in enumerate(FIELDS):
        s += f"st r{6 + i},_{k}\n"
    s += """Lframe_draw:
callx _R_GetColumn
st g0,_dc_source
bx _R_DrawColumnLow
.globl _ir_flush
_ir_flush:
ld _ir_used,r4
cmpobe 0,r4,Lframe_return
lda _ir_commands,r5
Lframe_flush:
"""
    for i, k in enumerate(FIELDS):
        s += f"ld {8 + i * 4}(r5),g2\nst g2,_{k}\n"
    return (
        s
        + """ldl (r5),g0
callx Lframe_draw
lda 32(r5),r5
subo 1,r4,r4
cmpobne 0,r4,Lframe_flush
ret
"""
    )


def advance(s):
    # The reviewed texture lookup and column callbacks use dc_* fields,
    # leaving rw_*, topfrac and bottomfrac private until the loop exits.
    stores = "".join(
        f"st {reg},_{field}\n"
        for reg, field in [
            ("r11", "rw_scale"),
            ("r15", "topfrac"),
            ("r10", "bottomfrac"),
            ("r8", "rw_x"),
        ]
    )
    a, b = s.split("LR_RenderSegLoop_b27:\n")
    for store in stores.splitlines(True):
        b = b.replace(store, "")
    return (
        a
        + "LR_RenderSegLoop_b27:\n"
        + b.replace("LR_RenderSegLoop_b28:\n", stores + "LR_RenderSegLoop_b28:\n")
    )


def segments(s):
    s = advance(s)
    s = s.replace(
        "_R_RenderSegLoop:\n",
        """_R_RenderSegLoop:
ld _framecount,g0
ld _ir_epoch,g1
cmpobe g0,g1,Lframe_ready
callx Lframe_begin
Lframe_ready:
""",
    )
    draw = "callx _R_GetColumn\nst g0,_dc_source\nld _colfunc,g0\ncallx (g0)\n"
    require(s.count(draw) == 3, "wall tiers")
    prefix, *tails = s.split(draw)
    s = prefix
    for i, tail in enumerate(tails):
        s += (
            f"""ld _ir_mode,g2
cmpobne 0,g2,Lframe_special{i}
{draw}Lframe_done{i}:
"""
            + tail
        )
    for i in range(3):
        s += f"Lframe_special{i}:\ncallx Lframe_wall\nb Lframe_done{i}\n"
    return (
        s
        + begin()
        + walls()
        + f""".comm _ir_camera,{len(CAMERA) * 4},4
.comm _ir_commands,{LIMIT * 32},4
.comm _ir_used,4,2
.comm _ir_count,4,2
.comm _ir_mode,4,2
.comm _ir_seen,4,2
.comm _ir_epoch,4,2
.comm _ir_valid,4,2
"""
    )


def plane_keys(save):
    # Compare exact visible input bytes, including translated animation
    # indices. Only the x range [minx,maxx] is consumed. Round outward to
    # aligned four-byte loads into the top and bottom clipping arrays.
    def field(offset, reg):
        if save:
            return f"st {reg},{offset}(r5)\n"
        return f"ld {offset}(r5),g7\ncmpobne {reg},g7,Lplane_fail\n"

    name = "save" if save else "check"
    code = f"""Lplane_{name}:
lda _visplanes,r4
lda _ir_planedata,r5
ld _flattranslation,r7
ld _skyflatnum,r8
ld _numflats,r9
ldconst 160,r10
Lplane_{name}_next:
ld 12(r4),r6
ld 16(r4),r13
"""
    code += field(12, "r6") + field(16, "r13")
    code += f"""cmpibg r6,r13,Lplane_{name}_advance
cmpobge r13,r10,Lplane_fail
cmpobge r6,r10,Lplane_fail
ld (r4),g0
ld 4(r4),g1
ld 8(r4),g2
"""
    code += field(0, "g0") + field(4, "g1") + field(8, "g2")
    code += f"""cmpobe g1,r8,Lplane_{name}_sky
cmpobge g1,r9,Lplane_fail
ld (r7)[g1*4],g1
Lplane_{name}_sky:
"""
    code += field(20, "g1")
    if save:
        # Valid BSP clipping produces disjoint opaque intervals. Reject
        # underfilled columns (e.g. missing textures) before publishing.
        code += """mov r6,g0
ldconst 255,g4
Lplane_height:
ldob 21(r4)[g0*1],g1
cmpobe g4,g1,Lplane_gap
ldob 343(r4)[g0*1],g2
cmpobl g2,g1,Lplane_fail
subo g1,g2,g2
addo 1,g2,g2
ld _ir_area[g0*4],g3
addo g2,g3,g3
st g3,_ir_area[g0*4]
Lplane_gap:
addo 1,g0,g0
cmpoble g0,r13,Lplane_height
"""
    for offset, slot in ((21, 24), (343, 188)):
        key = f"Lplane_{name}_{offset}"
        code += f"""lda {offset}(r4),g2
andnot 3,g2,g2
lda {slot}(r5),g3
lda {offset % 4}(r6),g0
andnot 3,g0,g0
lda {offset % 4}(r13),g1
{key}:
ld (g2)[g0*1],g4
"""
        if save:
            code += "st g4,(g3)[g0*1]\n"
        else:
            code += "ld (g3)[g0*1],g5\ncmpobne g4,g5,Lplane_fail\n"
        code += f"addo 4,g0,g0\ncmpoble g0,g1,{key}\n"
    code += f"""Lplane_{name}_advance:
lda 664(r4),r4
lda 352(r5),r5
cmpobl r4,r11,Lplane_{name}_next
"""
    if save:
        code += """mov 0,g0
ldconst 168,g2
Lplane_area:
ld _ir_area[g0*4],g1
cmpobne g1,g2,Lplane_fail
addo 1,g0,g0
cmpobl g0,r10,Lplane_area
"""
    return code


def planes(s):
    # Never touch HUD rows or cache masked walls and sprites. Plane
    # mismatches drain any deferred columns before ordinary plane drawing.
    head = (
        f"""ld _ir_mode,r12
cmpobe 0,r12,Lplane_normal
ld _ir_epoch,g0
ld _framecount,g1
cmpobne g0,g1,Lplane_fail
ld _lastvisplane,r11
lda _visplanes,g0
cmpoble r11,g0,Lplane_fail
and 3,g0,g1
cmpobne 0,g1,Lplane_fail
lda _visplanes+{664 * PLANES},g0
cmpobg r11,g0,Lplane_fail
ld _ir_used,g0
cmpobe 1,r12,Lplane_capture
ld _ir_count,g1
cmpobne g0,g1,Lplane_fail
ld _ir_planeend,g1
cmpobne g1,r11,Lplane_fail
"""
        + plane_keys(False)
        + """ld _I_VideoBuffer,g0
lda _ir_background,g1
ldconst 53760,g2
callx _ir_copy_aligned
ld _ir_hits,g0
addo 1,g0,g0
st g0,_ir_hits
b Lplane_valid
Lplane_capture:
st g0,_ir_count
st r11,_ir_planeend
"""
        + plane_keys(True)
        + """b Lplane_normal
Lplane_fail:
mov 0,g0
st g0,_ir_mode
cmpobne 2,r12,Lplane_normal
callx _ir_flush
Lplane_normal:
"""
    )
    s = s.replace("_R_DrawPlanes:\n", "_R_DrawPlanes:\n" + head)
    return (
        s.replace(
            "LR_DrawPlanes_b19:\nret",
            """LR_DrawPlanes_b19:
ld _ir_mode,g0
cmpobne 1,g0,Lplane_return
lda _ir_background,g0
ld _I_VideoBuffer,g1
ldconst 53760,g2
callx _ir_copy_aligned
Lplane_valid:
mov 1,g0
st g0,_ir_valid
mov 0,g0
st g0,_ir_mode
Lplane_return:
ret""",
        )
        + f""".comm _ir_planeend,4,2
.comm _ir_planedata,{352 * PLANES},4
.comm _ir_area,640,4
.comm _ir_background,53760,4
.comm _ir_hits,4,2
"""
    )
