"""Expose the two static span tail calls in the pinned v20 relocatable image.

GCC emits section-relative bx targets for these instead of symbol relocations.
Keep the same R_960_32 type and address, moving the addend into the symbol.
The linker can then substitute this function just like any other weak definition.
"""

import hashlib
import struct
import sys
from pathlib import Path

out = Path(sys.argv[1])
data = bytearray((out / "control.o").read_bytes())
if (
    hashlib.sha256(data).hexdigest()
    != "5428e75d71c4bc6fcb505584f4aa705e8a5e422ac0586fe5f4deeb0aae8d859d"
):
    raise ValueError("Expected the pinned GCC v20 platform object")


def section(index):
    start = struct.unpack_from("<I", data, 32)[0]
    return struct.unpack_from("<10I", data, start + index * 40)


text = section(1)[4]
rel = section(2)
symbols = section(rel[6])
names = section(symbols[6])[4]
for i in range(symbols[5] // 16):
    offset, value = struct.unpack_from("<II", data, symbols[4] + 16 * i)
    if data.startswith(b"_doom_span\0", names + offset):
        target = i
        break
else:
    raise ValueError("missing span")
sites = []
for at in range(rel[4], rel[4] + rel[5], 8):
    offset, info = struct.unpack_from("<II", data, at)
    if (
        offset
        and info == 0x202
        and struct.unpack_from("<II", data, text + offset - 4) == (0x84003000, value)
    ):
        struct.pack_into("<I", data, text + offset, 0)
        struct.pack_into("<I", data, at + 4, (target << 8) | 2)
        sites.append(offset)
if sites != [0x2D48C, 0x2D5B4]:
    raise ValueError(f"unrecognized span sites {sites}")
(out / "named.o").write_bytes(data)
