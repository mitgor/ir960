"""Bind reusable JT kernels only to the reviewed fixed-block encoder and decoder."""

import hashlib

from jt_patterns import (
    packed_matches,
    bounded_match,
    clear_words,
    forward_words,
    crc_setup,
    crc_words,
)
from ports.rtems.ten.loops import change


def optimize(s, packed=False):
    # This gate supplements the IR and wrapper checks. The bindings below
    # depend on register allocation, control flow and scratch lifetimes.
    if (
        hashlib.sha256(s.encode()).hexdigest()
        != "d9a1d6603c99587c50b80731d5946e2abec6d801b4afa01bf738a98050a8ce06"
    ):
        raise ValueError("unreviewed JT assembly")
    init, data = crc_setup("Lcrc_")
    s = change(s, "ldconst 0x1db71064,r13", "Lgz_crc_b2:", init)
    s = change(s, "Lgz_crc_b5:", "Lgz_crc_b7:", crc_words("Lgz_crc_b5", "Lgz_crc_b6"))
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
    s = change(s, "Lgz_block_b0:", "Lgz_block_b5:", clear_words("Lclear", 1024))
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
