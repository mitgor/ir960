"""Bind reusable JT kernels only to the reviewed fixed-block encoder and decoder."""

import hashlib

from jt_patterns import bounded_match, clear_words, forward_words, crc_setup, crc_words
from ports.rtems.ten.loops import change


def optimize(s):
    # This gate supplements the IR and wrapper checks. The bindings below
    # depend on register allocation, control flow and scratch lifetimes.
    if (
        hashlib.sha256(s.encode()).hexdigest()
        != "4da010daca5e2685c637df0fa21296335c8b9d44427622ac1028840db192697f"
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
        forward_words("Lcopy", "Lgz_unpack_b40"),
    )
    return s + data
