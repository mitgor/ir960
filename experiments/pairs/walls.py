"""Optional engine specialization. Cache the ordered wall pixels, not the HUD."""

# The pinned level loader fixes vertex coordinates, sector bindings and
# geometry within one level. Flags and specials share the word at line+16.
# Sector planes, player powers, map projection and colours remain dynamic.
keys = (
    "levelstarttic",
    "gamemap",
    "gameepisode",
    "numlines",
    "lines",
    "numsectors",
    "sectors",
    "cheating",
    "lightlev",
    "m_x",
    "m_x2",
    "m_y",
    "m_y2",
    "scale_mtof",
    "f_x",
    "f_y",
    "f_w",
    "f_h",
)


def capture(asm):
    # The clipped Bresenham kernel already computes the exact byte offset
    # in r6. During a miss, append that offset and colour after each store.
    # A full log can never become valid. Other line users never append.
    asm = asm.replace(
        "LAM_drawFline_b8:\n",
        """LAM_drawFline_b8:
ld _ir_capture,r8
lda _ir_pixels+32768,r9
""",
    )
    for block in (10, 14):
        marker = f"LAM_drawFline_b{block}:\n"
        head, tail = asm.split(marker)
        store = "stob g1,(r5)[r6*1]\n"
        label = f"LAM_drawFline_b{block}_skip"
        tail = tail.replace(
            store,
            store
            + f"""cmpobe 0,r8,{label}
cmpobge r8,r9,{label}
st r6,(r8)
st g1,4(r8)
addo 8,r8,r8
{label}:
""",
            1,
        )
        asm = head + marker + tail
    for block in (12, 16):
        marker = f"LAM_drawFline_b{block}:\n"
        asm = asm.replace(marker, marker + "st r8,_ir_capture\n")
    return asm


def snapshot(save, sectors):
    # Compare complete words, never a lossy fingerprint. Unroll the
    # inner loop while keeping the tail strictly inside the array.
    name, entry, stride, offset, words = (
        ("sectors", "_ir_planes", 88, 0, 2)
        if sectors
        else ("lines", "_ir_flags", 64, 16, 1)
    )
    label = "LAM_drawWalls_b0_" + ("save_" if save else "compare_") + name

    def item(i, bulk=True):
        seq = ""
        for j in range(words):
            idx = i * words + j
            dst = f"{4 * idx or ''}(r5)"
            addr = f"{i * stride + offset + 4 * j or ''}(r4)"
            if bulk:
                reg = f"r{8 + idx % 4}"
                if save:
                    seq += f"ld {addr},{reg}\n"
                    if idx % 4 == 3:
                        seq += f"stq r8,{4 * (idx - 3) or ''}(r5)\n"
                else:
                    if idx % 4 == 0:
                        seq += f"ldq {dst},r8\n"
                    seq += f"ld {addr},r7\ncmpobne r7,{reg},LAM_drawWalls_b0_miss\n"
            else:
                seq += f"ld {addr},r7\n"
                if save:
                    seq += f"st r7,{dst}\n"
                else:
                    seq += f"ld {dst},r8\ncmpobne r7,r8,LAM_drawWalls_b0_miss\n"
        return seq

    return f"""ld _{name},r4
lda {entry},r5
ld _num{name},r6
cmpobg 16,r6,{label}_tail
{label}:
{"".join(item(i) for i in range(16))}lda {stride * 16}(r4),r4
lda {64 * words}(r5),r5
subo 16,r6,r6
cmpoble 16,r6,{label}
{label}_tail:
cmpobe 0,r6,{label}_end
{label}_one:
{item(0, False)}lda {stride}(r4),r4
addo {4 * words},r5,r5
subo 1,r6,r6
cmpobne 0,r6,{label}_one
{label}_end:
"""


def header(save):
    data = "lda _ir_wallkey,r4\n"
    for i, k in enumerate((*keys, "allmap")):
        data += f"ld _{k},r5\n" if k != "allmap" else "ld _ir_am_plr,r5\nld 68(r5),r5\n"
        addr = f"{4 * i or ''}(r4)"
        if save:
            data += f"st r5,{addr}\n"
        else:
            data += f"ld {addr},r6\ncmpobne r5,r6,LAM_drawWalls_b0_miss\n"
    return data


def cache(asm):
    head, body = asm.split("_AM_drawWalls:\n")
    playback = "".join(
        f"""ldq {i or ""}(r4),r8
stob r9,(r5)[r8*1]
stob r11,(r5)[r10*1]
"""
        for i in range(0, 128, 16)
    )
    return (
        head
        + f"""_AM_drawWalls:
ld _numlines,r4
cmpibge 0,r4,LAM_drawWalls_b0_bypass
ldconst 2048,r5
cmpobg r4,r5,LAM_drawWalls_b0_bypass
ld _numsectors,r4
cmpibge 0,r4,LAM_drawWalls_b0_bypass
ldconst 512,r5
cmpobg r4,r5,LAM_drawWalls_b0_bypass
ld _ir_wallend,r12
cmpobe 0,r12,LAM_drawWalls_b0_miss
{header(False)}{snapshot(False, False)}{snapshot(False, True)}lda _ir_pixels,r4
ld _fb,r5
subo r4,r12,r6
ldconst 128,r7
cmpobg r7,r6,LAM_drawWalls_b0_tail
LAM_drawWalls_b0_play:
{playback}lda 128(r4),r4
subo r7,r6,r6
cmpoble r7,r6,LAM_drawWalls_b0_play
LAM_drawWalls_b0_tail:
cmpobe 0,r6,LAM_drawWalls_b0_done
LAM_drawWalls_b0_one:
ldl (r4),r8
stob r9,(r5)[r8*1]
addo 8,r4,r4
cmpobne r4,r12,LAM_drawWalls_b0_one
LAM_drawWalls_b0_done:
ret
LAM_drawWalls_b0_miss:
{header(True)}{snapshot(True, False)}{snapshot(True, True)}lda _ir_pixels,r4
st r4,_ir_capture
callx LAM_drawWalls_b0_original
ld _ir_capture,r4
mov 0,r5
st r5,_ir_capture
lda _ir_pixels+32768,r6
cmpobl r4,r6,LAM_drawWalls_b0_publish
mov 0,r4
LAM_drawWalls_b0_publish:
st r4,_ir_wallend
ret
LAM_drawWalls_b0_bypass:
mov 0,r5
st r5,_ir_wallend
LAM_drawWalls_b0_original:
{body}
.comm _ir_wallkey,{4 * (len(keys) + 1)},4
.comm _ir_flags,8192,4
.comm _ir_planes,4096,4
.comm _ir_pixels,32768,4
.comm _ir_capture,4,2
.comm _ir_wallend,4,2
"""
    )
