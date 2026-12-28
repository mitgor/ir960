"""Exercise the actual linked fast paths and compare against pixel oracles."""

import json
import sys
from pathlib import Path

from experiments.cross.direct import verify
from experiments.next.direct import BASE, Probe
from experiments.three.direct import put, signed, spans
from experiments.tune.direct import lines


def paired_columns(p):
    tex, light, screen = BASE, BASE + 4096, BASE + 16384
    p.mem[tex : tex + 256] = bytes(range(256))
    p.mem[light : light + 8192] = bytes((j * 7 + j // 256) & 255 for j in range(8192))
    p.word("colormaps", light)
    p.word("centery", 0)
    p.word("dc_source", tex)
    p.word("dc_x", 0)
    p.word("dc_yl", 0)
    cases = 0
    area = slice(screen - 16, screen + 64016)
    for n in [*range(1, 26), 63, 128, 199, 200]:
        for step in (0, 1, 4096, 5461, 5462, 11264, 11265, 65536, 0x800000, 0xFFFFFFFF):
            for length in (0, 127):
                start = 0x7EFFFF if not length else 0x8000
                offset = (cases % 32) * 256
                p.word("dc_colormap", light + offset)
                p.word("dc_postlength", length)
                p.word("dc_texturemid", start)
                p.word("dc_iscale", step)
                p.word("dc_yh", n - 1)
                put(p, "ylookup", 0, screen)
                # Odd and discontiguous destinations must stay byte-wide.
                x = 1 if cases % 17 == 0 else 0
                x2 = x + (3 if cases % 19 == 0 else 1)
                put(p, "columnofs", 0, x)
                put(p, "columnofs", 1, x2)
                expected = bytearray([165]) * 64032
                p.mem[area] = expected
                for i in range(n):
                    j = signed(start + i * step) >> 16
                    j = min(length - 1, max(j, 0)) if length else j & 127
                    expected[16 + 320 * i + x] = expected[16 + 320 * i + x2] = p.mem[
                        light + offset + j
                    ]
                p.call("R_DrawColumnLow")
                assert p.mem[area] == expected, (n, step, length, x, x2)
                cases += 1
    return cases


def backgrounds(p, cached):
    # One dynamic two-sided wall, sixteen one-sided walls. Exercise the
    # last flags and sector words in both the bulk and tail comparisons.
    world, verts, sectors, player, screen = [BASE + 4096 * i for i in range(5)]
    u = 65536
    for name, value in dict(
        numlines=17,
        lines=world,
        numsectors=17,
        sectors=sectors,
        ir_am_plr=player,
        fb=screen,
        f_w=32,
        f_h=24,
        f_x=0,
        f_y=0,
        m_x=0,
        m_y=0,
        m_x2=32 * u,
        m_y2=24 * u,
        scale_mtof=u,
        cheating=0,
        lightlev=0,
    ).items():
        p.word(name, value)
    for i in range(17):
        line = world + 64 * i
        vertex = verts + 16 * i
        y = (23 - i) * u
        p.put(vertex, u, y, 30 * u, y)
        p.put(line, vertex, vertex + 8)
        p.put(line + 16, 256)
        p.put(line + 48, sectors, sectors + 88 * 16 if i == 0 else 0)
    cases = 0

    def draw(top=0, last=176, light=0, dx=0):
        nonlocal cases
        area = slice(screen - 16, screen + 32 * 24 + 16)
        expected = bytearray([123 + cases]) * 800
        p.mem[area] = expected
        for i in range(17):
            color = top if i == 0 else last if i == 16 else 176 + light
            if color:
                at = 16 + 32 * (1 + i) + 1 - dx
                expected[at : at + 30] = bytes([color]) * 30
        cost = p.call("AM_drawWalls")
        assert p.mem[area] == expected, (cases, top, last, light)
        cases += 1
        return cost

    miss = draw()
    hit = draw()
    if cached:
        assert (
            hit < miss and p.get("ir_wallend") - p.symbols["ir_pixels"] == 16 * 30 * 8
        )
    p.put(sectors + 88 * 16, 1)
    draw(64)
    p.put(sectors + 88 * 16, 0, 1)
    draw(231)
    p.put(world + 16, 256 + (39 << 16))
    draw(184)
    p.put(world + 64 * 16 + 16, 0)
    draw(184, 0)
    p.put(player + 68, 1)
    draw(184, 99)
    p.word("lightlev", 1)
    draw(184, 99, 1)
    p.word("cheating", 1)
    draw(184, 177, 1)
    p.word("m_x", u)
    draw(184, 177, 1, 1)
    draw(184, 177, 1, 1)
    # New level with wider walls. A full record must be discarded.
    # A subsequent draw on a fresh background must include every pixel.
    p.word("levelstarttic", 1)
    p.word("f_w", 320)
    p.word("m_x", 0)
    p.word("m_x2", 320 * u)
    for i in range(17):
        p.put(verts + 16 * i + 8, 319 * u)
    for sectors_count in (17, 17, 513):
        p.word("numsectors", sectors_count)
        area = slice(screen - 16, screen + 320 * 24 + 16)
        expected = bytearray([123 + cases]) * (320 * 24 + 32)
        p.mem[area] = expected
        for i in range(17):
            at = 16 + 320 * (1 + i) + 1
            expected[at : at + 319] = bytes([184 if i == 0 else 177]) * 319
        p.call("AM_drawWalls")
        assert p.mem[area] == expected
        if cached:
            assert p.get("ir_capture") == p.get("ir_wallend") == 0
        cases += 1
    return cases


def run(out, variants=("pairs", "compiler", "cross", "gcc30")):
    data = {}
    for v in variants:
        elf = out / f"{v}.168.1.json.elf"
        cases = verify(
            elf,
            v
            in (
                "pairs",
                "compiler",
                "views",
                "frames",
                "median",
                "fast",
                "lean",
                "slim",
                "swift",
            ),
            range(34, 43),
        )
        cases["paired_columns"] = paired_columns(Probe(elf))
        p = Probe(elf)
        p.word("colormaps", BASE + 4096)
        cases["paired_spans"] = spans(p)["cases"]
        cases["backgrounds"] = backgrounds(
            Probe(elf),
            v
            in ("pairs", "views", "frames", "median", "fast", "lean", "slim", "swift"),
        )
        cases["lines"] = lines(Probe(elf))["cases"]
        data[v] = cases
        assert data[v] == data[variants[0]]
        print(v, sum(cases.values()), "linked checks passed")
    (out / "renderer.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
