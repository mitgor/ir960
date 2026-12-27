"""Name AM_drawMline and V_DrawPatchDirect tail relocations in a copy of the previous image."""

import hashlib
import json
import struct
import sys
from pathlib import Path

from experiments.ten.prepare import names


def redirect(data):
    def section(index):
        start = struct.unpack_from("<I", data, 32)[0]
        return struct.unpack_from("<10I", data, start + index * 40)

    text = section(1)[4]
    rel = section(2)
    syms = section(rel[6])
    strings = section(syms[6])[4]
    hits = []
    targets = {0x174C: (b"_AM_drawFline", 0x15D0), 0x470D4: (b"_V_DrawPatch", 0x46C50)}
    indices = {}
    for i in range(syms[5] // 16):
        k = syms[4] + 16 * i
        offset, value = struct.unpack_from("<II", data, k)
        for name, expected in targets.values():
            if data.startswith(name + b"\0", strings + offset):
                assert value == expected
                indices[name] = i
        if data.startswith(b"_plr\0", strings + offset) and value == 0xE4:
            hits.append(i)
    assert len(hits) == 1
    sites = []
    for at in range(rel[4], rel[4] + rel[5], 8):
        offset, info = struct.unpack_from("<II", data, at)
        if offset in targets:
            name, value = targets[offset]
            target = indices[name]
            assert info == 0x202 and struct.unpack_from(
                "<II", data, text + offset - 4
            ) == (0x84003000, value)
            struct.pack_into("<I", data, text + offset, 0)
            struct.pack_into("<I", data, at + 4, (target << 8) | 2)
            sites.append(offset)
    assert sorted(sites) == sorted(targets)
    return data


if __name__ == "__main__":
    out = Path(sys.argv[1])
    prev = json.loads(Path("results/engine.json").read_text())["doom"]["2000"]["runs"]
    (out / "targets").write_text("\n".join(names) + "\n")
    for v in ("full", "hot"):
        data = bytearray((out / (v + ".o")).read_bytes())
        assert hashlib.sha256(data).hexdigest() == prev[v]["image_sha256"]
        (out / (v + ".named")).write_bytes(redirect(data))
