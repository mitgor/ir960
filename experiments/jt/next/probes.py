"""Execute the private link redirects with random inputs and guard bytes."""

import json
from pathlib import Path
import random
import sys
import struct
from experiments.jt.compact.probes import check
from experiments.median.probes import BASE, setup


def extra(path):
    p = setup(path)
    rng = random.Random(960)
    # Stop at each unchanged continuation, in a direct-test copy only.
    for name, off, exit_offset, dest in [
        ("doom_nl_DG_DrawFrame", 336, 396, "next_rgb"),
        ("P_UpdateSpecials", 64, 180, "next_anim"),
        ("R_ClearPlanes", 8, 64, "next_clips"),
    ]:
        entry = p.symbols[name] + off
        assert p.cpu.rd32(entry) == 0x08000000 + p.symbols[dest] - entry
        p.symbols[dest] = entry
        p.put(p.symbols[name] + exit_offset, 0x0A000000)
    assert all(
        p.symbols[k] % 16 == 0
        for k in (
            "colors",
            "doom_platform_frames",
            "ceilingclip",
            "floorclip",
            "next_first",
        )
    )
    for i in range(128):
        src = p.symbols["colors"]
        data = bytes(rng.randrange(256) for _ in range(1024))
        p.mem[src : src + 1024] = data
        dst = BASE + 16384
        guard = b"\xac" * 16
        p.mem[dst - 16 : dst + 784] = guard * 50
        c = p.cpu
        c.r = [0] * 36
        c.r[1], c.r[31] = 0x600000, 0x600000 - 64
        c.r[17], c.r[29] = src, dst
        c.r[18] = i % 2
        c.run(p.symbols["next_rgb"], 5000)
        rgb = b"".join(data[k : k + 3][::-1] for k in range(0, 1024, 4))
        assert p.mem[dst - 16 : dst + 784] == guard + rgb + guard and c.r[18] == i % 2
    for width in range(321):
        for name in ("ceilingclip", "floorclip"):
            base = p.symbols[name]
            p.mem[base - 2 : base + 642] = b"\x91" * 644
        p.word("viewheight", 168)
        p.call("next_clips", 0, 0, 0, 0, width)
        for name, v in (("ceilingclip", -1), ("floorclip", 168)):
            base = p.symbols[name]
            assert p.mem[base - 2 : base + 642] == b"\x91" * 2 + struct.pack(
                "<h", v
            ) * width + b"\x91" * (642 - 2 * width)
    for i in range(128):
        p.word("leveltime", i * 871)
        expected = [bytearray([17]) * 1024 for _ in range(2)]
        for j, key in enumerate(("flattranslation", "texturetranslation")):
            p.word(key, BASE + j * 1024)
            p.mem[BASE + j * 1024 : BASE + (j + 1) * 1024] = expected[j]
        a = BASE + 4096
        for j in range(16):
            kind = rng.randrange(2)
            start, length, speed = (
                rng.randrange(224),
                rng.randrange(1, 32),
                rng.randrange(1, 20),
            )
            p.put(a, kind, 0, start, length, speed)
            a += 20
            for k in range(start, start + length):
                struct.pack_into(
                    "<I", expected[kind], 4 * k, start + (i * 871 // speed + k) % length
                )
        p.word("lastanim", a)
        p.call("next_anim", BASE + 4096)
        assert p.mem[BASE : BASE + 2048] == expected[0] + expected[1]
    return dict(palettes=128, clips=321, animations=128)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    path = root / "next.640.1.json.elf"
    results = extra(path)
    results.update(check(root / "compact.640.1.json.elf", path))
    print(results)
    (root / "checked.json").write_text(json.dumps(results, indent=2) + "\n")
