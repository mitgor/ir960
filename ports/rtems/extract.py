"""Separate one reviewed function and its types from target-preprocessed chain.c."""

import hashlib
from pathlib import Path
import re
import sys

EXPECTED = "c7a472743b9b5a286c86515b09754648f92a62d0a0a45f4338de6e8743053fe7"


def split(text):
    def section(start, end):
        if text.count(start) != 1:
            raise ValueError(f"expected exactly one {start}")
        pos = text.index(start)
        return text[pos : text.index(end, pos) + len(end)] + "\n"

    bodies = re.findall(
        r"^void _Chain_Initialize\([^;{}]*\)\n\{.*?^\}\n", text, re.M | re.S
    )
    if len(bodies) != 1:
        raise ValueError("expected one _Chain_Initialize definition")
    source = (
        section("typedef unsigned int unsigned32;", ";")
        + section("typedef struct Chain_Node_struct Chain_Node;", "} Chain_Control;")
        + section("static __inline__ void *_Addresses_Add_offset", "\n}")
        + section("static __inline__ Chain_Node *_Chain_Head(", "\n}")
        + section("static __inline__ Chain_Node *_Chain_Tail(", "\n}")
        + bodies[0]
    )
    if hashlib.sha256(source.encode()).hexdigest() != EXPECTED:
        raise ValueError("RTEMS chain initializer or supporting definitions changed")
    return source, text.replace(bodies[0], "", 1)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    source, rest = split((out / "chain.i").read_text())
    (out / "chain.c").write_text(source)
    (out / "rest.i").write_text(rest)
