"""Bind reusable JT kernels only to the reviewed fixed-block encoder and decoder."""

import hashlib

from jt_patterns import (
    packed_matches,
    bounded_match,
    clear_words,
    clear_halfword_slots,
    forward_words,
    crc_setup,
    crc_constant,
    crc_strips,
    crc_words,
)
from ports.rtems.ten.loops import change


def optimize(s, packed=False, *, compact=False):
    # This gate supplements the IR and wrapper checks. The bindings below
    # depend on register allocation, control flow and scratch lifetimes.
    if (
        hashlib.sha256(s.encode()).hexdigest()
        != "d9a1d6603c99587c50b80731d5946e2abec6d801b4afa01bf738a98050a8ce06"
    ):
        raise ValueError("unreviewed JT assembly")
    if compact and not packed:
        raise ValueError("compact codec requires the private packed ABI")
    init, data = crc_constant("Lcrc_constant") if compact else crc_setup("Lcrc_")
    crc_body = crc_strips if compact else crc_words
    s = change(s, "ldconst 0x1db71064,r13", "Lgz_crc_b2:", init)
    s = change(s, "Lgz_crc_b5:", "Lgz_crc_b7:", crc_body("Lgz_crc_b5", "Lgz_crc_b6"))
    # Table outputs are bounded to nine bits. Keep all end, invalid
    # symbol and output capacity checks, off the literal fallthrough.
    s = change(
        s,
        "ldconst 0x100,r14\ncmpobe g7,r14,Lgz_unpack_b46",
        "Lgz_unpack_b10:",
        "bbs 8,g7,Lgz_unpack_b16\n",
    )
    s = change(
        s,
        "Lgz_unpack_b16:",
        "Lgz_unpack_b18:",
        """cmpobl g6,g1,Lgz_unpack_b2
b Lgz_unpack_b41
Lgz_unpack_b16:
ldconst 0x100,r14
cmpobe g7,r14,Lgz_unpack_b46
ldconst 0x11d,r14
cmpobg g7,r14,Lgz_unpack_b45
cmpobe g7,r14,Lgz_unpack_b23
""",
    )
    # r9 is dead through the hash computation. Keep byte zero for an
    # early reject without another read. Earlier candidates come from
    # this block's freshly cleared table and precede the current index.
    s = change(
        s,
        "Lgz_block_b0:",
        "Lgz_block_b5:",
        clear_halfword_slots("Lclear", 1024)
        if compact
        else clear_words("Lclear", 1024),
    )
    s = s.replace("_gz_block:\nldconst 0x400,r13\n", "_gz_block:\n")
    s = s.replace(
        "Lgz_block_b8:\nldob (r4)[r8*1],g0", "Lgz_block_b8:\nldob (r4)[r8*1],r9"
    )
    s = s.replace("mulo r14,g0,g0\naddo g4,g0,g4", "mulo r14,r9,g0\naddo g4,g0,g4")
    s = change(
        s,
        "Lgz_block_b9:",
        "Lgz_block_b15:",
        "Lgz_block_b9:\n" + bounded_match("Lmatch", "Lgz_block_b16", 258),
    )
    # Keep g0:g1 live to the tail call. Only the fallback needs saves.
    s = change(s, "_gz_symbol:\n", "Lgz_symbol_b0:", "_gz_symbol:\n")
    s = change(
        s,
        "Lgz_symbol_b1:",
        "lda -88(g2),g0",
        """Lgz_symbol_b1:
ldos _gz_encode_table[g2*2],g3
ldconst 0x1ff,r14
and r14,g3,g2
shro 9,g3,g3
bx _gz_put
Lgz_symbol_b2:
mov g0,r4
mov g1,r5
""",
    )
    s = change(
        s,
        "Lgz_unpack_b33:",
        "Lgz_unpack_b40:",
        (packed_matches if packed else forward_words)("Lcopy", "Lgz_unpack_b40"),
    )
    if compact:
        s = private_block(s)
    return (pack_literals(s) if packed else s) + data


def pack_literals(s):
    """Accumulate literal groups in r12. Flush before matches and end codes.

    r13 points to the aligned output word. Each duplicate lookup retains
    the bit-limit, output-limit and symbol checks of the reviewed loop.
    The existing scalar path finishes a partial word after a match.
    """
    start = s.index("Lgz_unpack_b2:")
    end = s.index("bbs 8,g7,Lgz_unpack_b16", start)
    lookup = s[start:end]
    body = """Lgz_unpack_b11:
and 3,g4,g5
cmpobne 0,g5,Lliteral_byte
addo g2,g4,r13
mov g7,r12
"""
    for lane in (1, 2, 3):
        prefix = f"Lliteral_{lane}_"
        body += "addo 1,g4,g4\ncmpobge g6,g1,Lliteral_error\n"
        body += lookup.replace("Lgz_unpack_b", prefix)
        body += f"""bbs 8,g7,Lliteral_flush
cmpobge g4,g3,Lliteral_error
shlo {8 * lane},g7,g7
or g7,r12,r12
"""
    body += """st r12,(r13)
addo 1,g4,g4
cmpobl g6,g1,Lgz_unpack_b2
b Lgz_unpack_b41
Lliteral_byte:
stob g7,(g2)[g4*1]
addo 1,g4,g4
cmpobl g6,g1,Lgz_unpack_b2
b Lgz_unpack_b41
Lliteral_error:
st r12,(r13)
b Lgz_unpack_b41
Lliteral_flush:
st r12,(r13)
"""
    return change(s, "Lgz_unpack_b11:", "Lgz_unpack_b16:", body)


def private_block(s):
    """Only gz_encode may call this block. Its length guard bounds i+1 by 4096."""
    old = "ld (r7)[g0*4],r10\nst g2,(r7)[g0*4]"
    if s.count(old) != 1 or "ldconst 0x1000,r14\ncmpobg r5,r14,Lgz_encode_b2" not in s:
        raise ValueError("unverified offset bound")
    s = s.replace(old, "ldos (r7)[g0*2],r10\nstos g2,(r7)[g0*2]")
    # Literals are bytes. Inline the fixed table and bit writer, including
    # zero at a fresh word boundary and the spill across a word.
    return change(
        s,
        "Lgz_block_b16:",
        "addo 1,r8,r8",
        """Lgz_block_b16:
ldob (r4)[r8*1],g2
ldos _gz_encode_table[g2*2],g3
ldconst 511,r14
and r14,g3,g2
shro 9,g3,g3
shro 5,g1,g5
and 31,g1,g4
mov 0,g6
cmpobe 0,g4,Lput_empty
ld (r6)[g5*4],g6
Lput_empty:
shlo g4,g2,g7
or g7,g6,g6
st g6,(r6)[g5*4]
addo g3,g1,g1
addo g3,g4,g6
ldconst 32,r14
cmpoble g6,r14,Lput_done
subo g4,r14,g4
shro g4,g2,g2
st g2,4(r6)[g5*4]
Lput_done:
""",
    )
