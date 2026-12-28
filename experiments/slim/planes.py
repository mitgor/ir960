"""Preserve the exact packed coordinate on the reviewed renderer."""


def sweep(s):
    # The right endpoint already holds one past the last pixel. Send it
    # directly to the private entry.
    return (
        resident(s)
        .replace("subo 1,r4,r9\nLedge_b", "Ledge_b")
        .replace("mov r9,g2\ncallx _ir_project", "mov r4,g2\ncallx _ir_project")
    )


def project(s):
    s = s.replace(
        "subo r5,r6,g5\naddo 1,g5,g5\ncmpoble g1,g12", "subo r5,r6,g5\ncmpoble g1,g12"
    )
    # Keep the clamped light index alongside the packed step. Both entries
    # publish the cache on row misses, including calls to public R_MapPlane.
    for i in range(2):
        s = s.replace(
            "st g4,_ir_packedstep[r4*4]",
            f"""shri 20,r7,g5
ldconst 127,r9
cmpoble g5,r9,Lz{i}
mov r9,g5
Lz{i}:
stl g4,_ir_packedstep[r4*8]""",
            1,
        )
    s = s.replace("_ir_packedstep,804", "_ir_packedstep,1608").replace(
        "ld _ir_packedstep[r4*4],g4", "ldl _ir_packedstep[r4*8],g4"
    )
    a = s.index("Lray_hit:")
    b = s.index("shri 20,r7,g0", a)
    c = s.index("shro 8,g2,r11", b)
    old = (
        s[a:b]
        .replace("Lray_hit:", "Lray_wide:")
        .replace("Lray_len", "Lwide_len")
        .replace("Lray_signs", "Lwide_signs")
        .replace("Lray_cos", "Lwide_cos")
        .replace("Lray_sin", "Lwide_sin")
    )
    # For q = integer + frac/65536, the high word of emul(x,frac<<16)
    # gives floor(x*frac/65536) for unsigned x. Correct for signed x,
    # then add the integer part. Cache the two signs in spare scale bits.
    s = (
        s[:a]
        + """Lray_hit:
shlo 16,r9,r8
emul r7,r8,g2
bbc 31,r7,Lray_len
subo r8,g3,g3
Lray_len:
addo r7,g3,r8
emul r10,r8,g2
emul r11,r8,r12
bbc 31,r8,Lray_signs
subo r10,g3,g3
subo r11,r13,r13
Lray_signs:
bbc 31,r9,Lray_cos
subo r8,g3,g3
Lray_cos:
bbc 30,r9,Lray_sin
subo r8,r13,r13
Lray_sin:
addo g3,g6,r14
subo r13,g7,r15
Lrow_light:
ld (g10)[g5*4],g2
"""
        + s[c:]
    )
    return (
        stream(scale_steps(s)).replace(
            "stq r8,_ir_rays[r5*16]",
            """shro 16,r9,g0
cmpobne 1,g0,Lray_wide
shri 16,r10,g0
shri 16,r11,g1
addo 1,g0,g0
addo 1,g1,g1
or g0,g1,g0
cmpobl 1,g0,Lray_wide
bbc 31,r10,Laxis_y
setbit 31,r9,r9
Laxis_y:
bbc 31,r11,Laxis_done
setbit 30,r9,r9
Laxis_done:
shlo 16,r10,r10
shlo 16,r11,r11
stq r8,_ir_rays[r5*16]""",
        )
        + old
        + "b Lrow_light\n"
    )


def resident(s):
    # A translated, immutable flat in the owned bank can feed the sweep
    # without acquiring/releasing a WAD cache reference. The normal entry
    # retains the original acquisition on first use and in generic modes.
    a = s.index("ld _spanfunc,g1\nlda _R_DrawSpanLow,g2", s.index("LR_DrawPlanes_b11:"))
    b = s.index("ld _planeheight,g2", a)
    guard = (
        s[a:b]
        .replace("cmpobge r5,g2,Lmedian_generic\ncmpobg r7,g2,Lmedian_generic\n", "")
        .replace("Lmedian_generic", "Lsweep_setup_done")
    )
    s = s.replace(
        "LR_DrawPlanes_b7:\n",
        """LR_DrawPlanes_b7:
mov 0,r15
"""
        + guard
        + """ld _ir_flat_palette,g2
cmpobne g1,g2,Lsweep_setup_done
ld _basexscale,g2
ld _baseyscale,g3
ldconst 65535,g4
addo g4,g2,g2
addo g4,g3,g3
addo g4,g4,g4
cmpobg g2,g4,Lsweep_setup_done
cmpobg g3,g4,Lsweep_setup_done
mov g1,r15
Lsweep_setup_done:
""",
    )
    a = s.index("ld _firstflat,g1", s.index("LR_DrawPlanes_b10:"))
    b = s.index("mov r4,g0", a)
    # Bound checks precede any private access. Use the already calculated
    # one-past endpoint throughout.
    s = s.replace(
        "LR_DrawPlanes_b11:\n",
        """LR_DrawPlanes_b11:
ld _basexscale,g2
ld _baseyscale,g3
ldconst 65535,g4
addo g4,g2,g2
addo g4,g3,g3
addo g4,g4,g4
cmpobg g2,g4,Lmedian_generic
cmpobg g3,g4,Lmedian_generic
""",
    )
    return (
        s[:a]
        + """ld _flattranslation,g2
ld (g2)[g0*4],g0
cmpobe 0,r15,Lsweep_load
ldconst 2048,g3
cmpobge g0,g3,Lsweep_load
ld _ir_flat_slot[g0*4],g5
cmpobe 0,g5,Lsweep_load
ld 16(r6),g3
ldconst 160,g2
cmpobge g3,g2,Lsweep_load
cmpobge r4,g2,Lsweep_load
ld (r6),g2
ld _viewz,g1
subo g1,g2,g2
cmpible 0,g2,Lsweep_height
subo g2,0,g2
bbs 31,g2,Lsweep_load
Lsweep_height:
st g2,_planeheight
stob r10,22(r6)[g3*1]
stob r10,20(r6)[r4*1]
addo 1,g3,g4
mov r4,g3
ld 8(r6),g1
ld _extralight,g0
shri 4,g1,g1
addo g0,g1,g1
cmpible 0,g1,Lsweep_light
mov 0,g1
Lsweep_light:
cmpibge 15,g1,Lsweep_ready
mov 15,g1
Lsweep_ready:
shlo 9,g1,g0
lda _zlight[g0*1],g0
st g0,_planezlight
subo 1,g5,g5
mov r6,g0
mov r15,g1
callx Lmedian_sweep
b LR_DrawPlanes_b18
Lsweep_load:
ld _firstflat,g1
addo g0,g1,r4
"""
        + s[b:]
    )


def scale_steps(s):
    # Base scales in the pinned projection are strictly smaller than one.
    a = s.index("ld _basexscale,g1", s.index("Lrow_b7:"))
    b = s.index("shlo 10,r12,g4", a)
    return (
        s[:a]
        + """ld _basexscale,r8
ld _baseyscale,r9
shlo 16,r8,r10
shlo 16,r9,r11
emul r7,r10,g2
emul r7,r11,r12
bbc 31,r7,Lstep_nonnegative
subo r10,g3,g3
subo r11,r13,r13
Lstep_nonnegative:
bbc 31,r8,Lstep_y
subo r7,g3,g3
Lstep_y:
bbc 31,r9,Lstep_done
subo r7,r13,r13
Lstep_done:
mov g3,r12
st r12,_cachedxstep[r4*4]
st r13,_cachedystep[r4*4]
"""
        + s[b:]
    )


def stream(s):
    # Change the fill write granularity from eight halfwords to one quad.
    a = s.index("Lshade_row:")
    b = s.index("lda 64(r8),r8", a)
    return (
        s[:a]
        + """Lshade_row:
mov 8,r6
Lshade_pack:
"""
        + "".join(
            f"""ldob {2 * i}(r8),r{12 + i}
ldob {2 * i + 1}(r8),r5
ldos (r10)[r{12 + i}*2],r{12 + i}
ldos (r10)[r5*2],r5
shlo 16,r5,r5
or r5,r{12 + i},r{12 + i}
"""
            for i in range(4)
        )
        + """stq r12,(r7)
addo 8,r8,r8
addo 16,r7,r7
subo 1,r6,r6
cmpobne 0,r6,Lshade_pack
lda 1920(r7),r7
"""
        + s[s.index("subo 1,r9,r9", b) :]
    )
