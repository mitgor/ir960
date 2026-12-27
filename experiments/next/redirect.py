"""Fix the one section-relative thinker pointer in the two pinned input images."""

import hashlib
import json
import struct
import sys
from pathlib import Path


def redirect(data):
    def section(i):
        (start,) = struct.unpack_from("<I", data, 32)
        return struct.unpack_from("<10I", data, start + 40 * i)

    rel = section(2)
    sym = section(rel[6])
    names = section(sym[6])[4]
    (target,) = [
        i
        for i in range(sym[5] // 16)
        if data.startswith(
            b"_P_MobjThinker\0",
            names + struct.unpack_from("<I", data, sym[4] + 16 * i)[0],
        )
    ]
    (value,) = struct.unpack_from("<I", data, sym[4] + 16 * target + 4)
    assert value == 0x220C0
    (at,) = [
        p
        for p in range(rel[4], rel[4] + rel[5], 8)
        if struct.unpack_from("<II", data, p) == (0x22358, 0x202)
    ]
    addr = section(1)[4] + 0x22358
    assert struct.unpack_from("<II", data, addr - 4) == (0x8CA03000, value)
    struct.pack_into("<I", data, addr, 0)
    struct.pack_into("<I", data, at + 4, (target << 8) | 2)
    return data


if __name__ == "__main__":
    out = Path(sys.argv[1])
    prev = json.loads(Path("results/three.json").read_text())["doom"]["2000"]["runs"]
    for v in ("final", "gcc20"):
        data = bytearray((out / (v + ".o")).read_bytes())
        assert hashlib.sha256(data).hexdigest() == prev[v]["image_sha256"]
        (out / (v + ".named")).write_bytes(redirect(data))
