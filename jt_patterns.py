"""JT instruction templates. Callers must establish the documented ABI and bounds."""


def crc_entry(x, polynomial=0xEDB88320):
    for _ in range(8):
        x = (x >> 1) ^ (polynomial if x & 1 else 0)
    return x


def crc_setup(prefix, polynomial=0xEDB88320):
    """Emit the two nibble tables and scratch initialization for reflected CRC32.

    g2 points to 256 aligned scratch words. Preserves g0:g2, sets r8/r9
    to the byte mask and initial state, clobbers g3:g6, r4:r5 and r10:r13.
    """
    if not 0 <= polynomial <= 0xFFFFFFFF:
        raise ValueError("CRC polynomial")

    def entry(i):
        return crc_entry(i, polynomial)

    # CRC table generation is linear over XOR. Keep the 256 scratch
    # stores and rebuild the complete table on each call.
    low = [entry(i) for i in range(16)]
    high = [entry(i << 4) for i in range(16)]
    if any(low[i & 15] ^ high[i >> 4] != entry(i) for i in range(256)):
        raise ValueError("CRC basis")
    # Keep four low contributions in registers. A simple word store
    # works even if the caller's scratch is only four-byte aligned.
    init = """ldconst 0xffffffff,r9
ldconst 0xff,r8
lda Lcrc_low,r4
lda Lcrc_high,r5
mov g2,g3
mov 16,g4
Lcrc_row:
ld (r5),g5
mov 4,g6
Lcrc_col:
ld (r4),r10
ld 4(r4),r11
ld 8(r4),r12
ld 12(r4),r13
xor g5,r10,r10
xor g5,r11,r11
xor g5,r12,r12
xor g5,r13,r13
st r10,(g3)
st r11,4(g3)
st r12,8(g3)
st r13,12(g3)
addo 16,g3,g3
addo 16,r4,r4
subo 1,g6,g6
cmpobne 0,g6,Lcrc_col
lda Lcrc_low,r4
addo 4,r5,r5
subo 1,g4,g4
cmpobne 0,g4,Lcrc_row
"""
    s = ""
    for name, words in (("low", low), ("high", high)):
        s += f"Lcrc_{name}:\n.long " + ",".join(map(hex, words)) + "\n"
    return init.replace("Lcrc_", prefix), s.replace("Lcrc_", prefix)


CRC_BYTE = """and r8,g5,g6
ld (g2)[g6*4],g6
shro 8,g5,g5
xor g5,g6,g5
"""


def crc_words(start, loop):
    """Process four bytes per iteration. g0 is word-aligned, g3 = n-3
    for n >= 4. g4 returns the byte index and g5 the state for the tail.
    Clobbers g6:g7 and r4. Requires the crc_setup register contract.
    """
    # Packed little-endian words. Only whole groups reach this loop.
    # The existing scalar tail uses g4 as the byte index.
    return (
        (
            """Lgz_crc_b5:
mov r9,g5
mov 0,g4
mov g0,g7
Lgz_crc_b6:
ld (g7),r4
addo 4,g7,g7
xor r4,g5,g5
"""
            + CRC_BYTE * 4
            + """addo 4,g4,g4
cmpobl g4,g3,Lgz_crc_b6
"""
        )
        .replace("Lgz_crc_b5", start)
        .replace("Lgz_crc_b6", loop)
    )


def bounded_match(loop, reject, limit):
    """Compare two byte streams after checking the first byte.

    r4 points to input, r5 is its length, r8 is the current index, r10
    is the earlier index plus one, r9 holds byte zero. Both positions
    have at least two readable bytes. Return length in r9 on a match.
    Clobbers g0,g2:g5. Never read beyond the limit or input.
    """
    if not 2 <= limit <= 0xFFFFFFFF:
        raise ValueError("invalid match limit")
    return f"""subo 1,r10,g0
addo r4,g0,g0
ldob (g0),g4
addo r4,r8,g2
cmpobne g4,r9,{reject}
subo r8,r5,g3
ldconst {limit},g4
cmpo g3,g4
sell g4,g3,g3
addo g2,g3,g3
addo 1,g0,g0
addo 1,g2,g2
{loop}:
ldob (g2),g4
ldob (g0),g5
addo 1,g0,g0
cmpobne g4,g5,{loop}_done
addo 1,g2,g2
cmpobne g2,g3,{loop}
{loop}_done:
subo r4,g2,r9
subo r8,r9,r9
"""


def clear_words(loop, words):
    """Clear a multiple of eight words at r7. Clobbers g0:g2."""
    if words <= 0 or words % 8 or words >= 1 << 30:
        raise ValueError("invalid clear count")
    return (
        f"""mov r7,g0
ldconst {words // 8},g1
mov 0,g2
{loop}:
"""
        + "".join(f"st g2,{off}(g0)\n" for off in range(0, 32, 4))
        + f"""lda 32(g0),g0
subo 1,g1,g1
cmpobne 0,g1,{loop}
"""
    )


def forward_words(label, done):
    """Expand an overlapping byte copy into aligned four-byte groups.

    g2 is a word-aligned, padded buffer, g4 is the destination index,
    r4 the positive distance <= index and g5 the bounded count.
    Each new word starts with a zero-extending store. Never hoist the
    next load above its preceding store, even at distance one.
    Clobbers g7, r5 and r6. Preserves g4 and g5 updates on all exits.
    """
    return f"""{label}:
cmpobe 0,g5,{done}
and 3,g4,r5
cmpobne 0,r5,{label}_scalar
cmpobg 4,g5,{label}_scalar
{label}_bulk:
subo r4,g4,g7
addo g2,g7,r5
addo g2,g4,r6
ldob (r5),g7
st g7,(r6)
ldob 1(r5),g7
stob g7,1(r6)
ldob 2(r5),g7
stob g7,2(r6)
ldob 3(r5),g7
addo 4,g4,g4
stob g7,3(r6)
subo 4,g5,g5
cmpoble 4,g5,{label}_bulk
b {label}
{label}_scalar:
subo r4,g4,g7
ldob (g2)[g7*1],g7
cmpobne 0,r5,{label}_byte
st g7,(g2)[g4*1]
b {label}_next
{label}_byte:
stob g7,(g2)[g4*1]
{label}_next:
addo 1,g4,g4
subo 1,g5,g5
b {label}
"""


def packed_matches(label, done):
    """Same ABI as forward_words. Also clobbers r7, r8, r12 and r13.

    The destination is word-aligned after the scalar peel. Distance >=4
    guarantees a full source word precedes it. Both aligned loads of a
    straddling source are inside the initialized prefix. The following
    iteration may depend on the word just written.
    """
    base = forward_words(label, done)
    header = f"""{label}_bulk:
cmpobg 4,r4,{label}_overlap
subo r4,g4,g7
and 3,g7,r5
subo r5,g7,g7
addo g2,g7,r6
addo g2,g4,r7
cmpobne 0,r5,{label}_shift
{label}_words:
ld (r6),g7
addo 4,r6,r6
st g7,(r7)
addo 4,r7,r7
subo 4,g5,g5
cmpoble 4,g5,{label}_words
b {label}_end
{label}_shift:
shlo 3,r5,r5
subo r5,r10,r8
ld (r6),r12
{label}_join:
ld 4(r6),r13
shro r5,r12,g7
shlo r8,r13,r12
or r12,g7,g7
st g7,(r7)
mov r13,r12
addo 4,r6,r6
addo 4,r7,r7
subo 4,g5,g5
cmpoble 4,g5,{label}_join
{label}_end:
subo g2,r7,g4
b {label}
{label}_overlap:
"""
    return base.replace(f"{label}_bulk:\n", header).replace(
        f"cmpoble 4,g5,{label}_bulk", f"cmpoble 4,g5,{label}_overlap"
    )


def crc_constant(prefix):
    """Private scratch ABI only. The caller cannot observe the scratch table."""
    entries = [hex(crc_entry(i)) for i in range(256)]
    pool = ".align 4\n" + prefix + ":\n"
    for i in range(0, 256, 8):
        pool += ".long " + ",".join(entries[i : i + 8]) + "\n"
    return f"ldconst 0xffffffff,r9\nldconst 0xff,r8\nlda {prefix},g2\n", pool


def crc_strips(start, loop):
    """Four word-aligned loads per strip. Enter at the residual word count."""
    # g3 = n-3. Address the last four words relative to a running end.
    # Never dereference a partial word, even on the first strip.
    step = "xor r4,g5,g5\n" + CRC_BYTE * 4
    s = f"""{start}:
mov r9,g5
andnot 3,g1,g4
addo g0,g4,g7
and 12,g4,r5
andnot 15,g4,r6
subo r6,g7,r6
cmpobe 0,r5,{loop}_next
cmpobe 4,r5,{loop}_3
cmpobe 8,r5,{loop}_2
b {loop}_1
{loop}_next:
addo 16,r6,r6
"""
    for i in range(4):
        s += f"{loop}_{i}:\nld {4 * i - 16}(r6),r4\n" + step
    return s + f"cmpobne r6,g7,{loop}_next\n"


def clear_halfword_slots(label, slots):
    """Clear four-byte-aligned private storage at r7. Clobbers g0:g7."""
    if slots < 32 or slots % 32 or slots >= 1 << 30:
        raise ValueError("invalid short table")
    return f"""mov r7,g0
lda {slots * 2}(g0),g1
movq 0,g4
{label}_align:
and 15,g0,g2
cmpobe 0,g2,{label}_aligned
st g4,(g0)
addo 4,g0,g0
b {label}_align
{label}_aligned:
lda -64(g1),g3
cmpobg g0,g3,{label}_tail
{label}:
stq g4,(g0)
stq g4,16(g0)
stq g4,32(g0)
stq g4,48(g0)
lda 64(g0),g0
cmpoble g0,g3,{label}
{label}_tail:
cmpobe g0,g1,{label}_done
st g4,(g0)
addo 4,g0,g0
b {label}_tail
{label}_done:
"""
