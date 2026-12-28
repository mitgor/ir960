"""Private span setup on the reviewed renderer."""


def sweep(s):
    a = s.index("Ledge_next:")
    b = s.index("Lflat_copy:", a)
    z = s[a:b].replace("mov r4,g2\n", "").replace("r4", "g14")
    z = "mov r4,g14\n" + z.replace("Ledge_finish:", "Ledge_finish:\nmov 0,g14")
    # When the top is unchanged only the lower edge can start or end spans.
    z = z.replace("cmpobne r6,r8,Ledge_b5", "cmpobne r6,r8,Ledge_bottom")
    z = z.replace(
        "Ledge_diff:",
        """Ledge_bottom:
cmpibl r6,r8,Ledge_b16
cmpibge r6,r5,Ledge_b8
b Ledge_b20
Ledge_diff:""",
    )
    return scales(s[:a] + z + s[b:])


def project(s):
    a = s.index("_ir_project:")
    head, z = s[:a], s[a:]
    # g14 is private scratch between the edge loop and the leaf kernels.
    z = z.replace("movt g0,r4", "movl g0,r4").replace("subo r5,r6,g5", "subo r5,g14,g5")
    # A single load delivers both pre-shifted step coefficients and
    # sign masks for all row misses.
    a = z.index("ld _basexscale,r8")
    b = z.index("emul r7,r10,g2", a)
    z = z[:a] + "ldq _ir_scale4,r8\n" + z[b:]
    return endpoint(head + strip(axis(z)))


def scales(s):
    return s.replace(
        "Lmedian_sweep:",
        """Lmedian_sweep:
ld _basexscale,r4
ld _baseyscale,r5
shlo 16,r4,r6
shlo 16,r5,r7
stq r4,_ir_scale4
.comm _ir_scale4,16,4""",
    )


def spans(s):
    return strip_code(s)


def axis(z):
    # With no step in the high half, only a carry from packed Y can
    # change the X sample. Check the endpoint for that carry.
    z = z.replace(
        "cmpoble g1,g12,Lrow_cold\nldq Lwidth",
        """cmpoble g1,g12,Lrow_cold
cmpobl g4,g12,Lvertical
Lnormal_width:
ldq Lwidth""",
    )
    return (
        z
        + """
Lvertical:
mulo g5,g4,r8
addo g3,r8,r8
xor g3,r8,r8
shro 26,r8,r8
cmpobne 0,r8,Lnormal_width
shro 26,g3,r8
lda (g1)[r8*2],g1
ldq Lvertical_width[g5*16],r12
addo g0,r15,r10
addo g0,r12,g0
bx (r13)
.align 4
Lvertical_width:
"""
        + "".join(
            f".long {-2 * (-k % 32)},Lvertical_loop+{16 * (-k % 32)},64512,{k * 2}\n"
            for k in range(161)
        )
        + """Lvertical_loop:
"""
        + "".join(
            f"""and r14,g3,r5
ldos (g1)[r5*2],r5
stos r5,{i * 2}(g0)
addo g4,g3,g3
"""
            for i in range(32)
        )
        + """lda 64(g0),g0
cmpobne g0,r10,Lvertical_loop
ret
"""
    )


def strip(s):
    # Right-align every span in a fixed strip. Stop on the last write.
    a = s.index("Lwidth:")
    b = s.index("Lray_miss:", a)
    table = "Lwidth:\n" + "".join(
        f".long {-2 * (160 - k)},_ir_bulk+{20 * (160 - k)},64512,0\n"
        for k in range(161)
    )
    return (s[:a] + table + s[b:]).replace(
        "ldq Lwidth[g5*16],r12\naddo g0,r15,r10", "ldq Lwidth[g5*16],r12"
    )


def strip_code(s):
    s = s[: s.index("Lshaded_bulk:")]
    body = """shro 26,g3,r5
modify r14,g3,r5
ldos (g1)[r5*2],r5
stos r5,{}(g0)
addo g4,g3,g3
"""
    return (
        s
        + "".join(body.format(2 * i) for i in range(160)).removesuffix(
            "addo g4,g3,g3\n"
        )
        + "ret\n"
    )


def endpoint(s):
    # For shaded spans the destination is anchored to the exclusive end.
    # Convert back to the initial pixel on a sparse or vertical draw.
    a = s.index("_ir_project:")
    head, z = s[:a], s[a:]
    z = z.replace("lda (g0)[r5*2],g0", "lda -320(g0)[g14*2],g0")
    z = z.replace("ldq Lwidth[g5*16],r12\naddo g0,r12,g0", "ldq Lwidth[g5*16],r12")
    for label in ("Lrow_plain:",):
        z = z.replace(label, label + "\nlda 320(g0),g0\nshlo 1,g5,r8\nsubo r8,g0,g0")
    # A rare carry uses the normal path and its original end pointer.
    z = z.replace(
        "shro 26,g3,r8\nlda (g1)[r8*2],g1",
        "lda 320(g0),g0\nshlo 1,g5,r8\nsubo r8,g0,g0\nshro 26,g3,r8\nlda (g1)[r8*2],g1",
    )
    return head + z
