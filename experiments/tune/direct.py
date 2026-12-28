"""Call the linked routines directly with independent small reference models."""

import itertools
import json
import random
import re
import struct
import sys
from pathlib import Path

from i960fast import CPU

MASK = 0xFFFFFFFF
# Keep synthetic data above the optional flat and lighting banks.
BASE = 0x500000
SENTINEL = 0xA5


class Image:
    def __init__(self, path):
        data = path.read_bytes()
        self.symbols = {
            name: int(addr, 16)
            for addr, name in re.findall(
                r"^\s*(0x[0-9a-f]+)\s+_(\w+)$",
                Path(str(path) + ".map").read_text(),
                re.M,
            )
        }
        self.cpu = CPU(8 << 20, 0x100000, BASE - 0x100000)
        self.mem = self.cpu.mem
        (offset,) = struct.unpack_from("<I", data, 28)
        size, count = struct.unpack_from("<HH", data, 42)
        for i in range(count):
            kind, start, addr, _, length, _ = struct.unpack_from(
                "<6I", data, offset + i * size
            )
            if kind == 1:
                assert addr + length < BASE
                self.mem[addr : addr + length] = data[start : start + length]

    def word(self, name, x):
        struct.pack_into("<I", self.mem, self.symbols[name], x & MASK)

    def call(self, name, *args):
        c = self.cpu
        c.r = [0] * 36
        c.r[1], c.r[31] = 0x600000, 0x600000 - 64
        c.r[16 : 16 + len(args)] = args
        c.r[24:29] = [100 + i for i in range(5)]
        before = c.steps
        c.run(self.symbols[name], 200000)
        assert (
            not c.frames
            and c.r[1] == 0x600000
            and c.r[24:29] == [100 + i for i in range(5)]
        )
        return c.steps - before


def lines(im):
    rng = random.Random(960)
    tests = steps = 0
    for width, height in [(9, 9), (320, 200)]:
        corners = list(
            itertools.product((0, width // 2, width - 1), (0, height // 2, height - 1))
        )
        if width == 9:
            points = list(itertools.product(range(width), range(height)))
            cases = itertools.product(points, repeat=2)
        else:
            points = [
                (rng.randrange(width), rng.randrange(height)) for _ in range(1024)
            ]
            cases = itertools.chain(
                itertools.product(corners, repeat=2), zip(points[::2], points[1::2])
            )
        im.word("fb", BASE)
        im.word("f_w", width)
        im.word("f_h", height)
        area = slice(BASE - 16, BASE + width * height + 16)
        blank = bytes([SENTINEL]) * (width * height + 32)
        for (x, y), (xx, yy) in cases:
            # Round the minor-axis displacement to nearest, breaking ties
            # toward the end of the line. No incremental error accumulator.
            expected = bytearray(blank)
            n = max(abs(xx - x), abs(yy - y))
            color = rng.randrange(256)
            if color == SENTINEL:
                color = 0
            for i in range(n + 1):

                def lerp(a, b):
                    delta = (2 * i * abs(b - a) + n) // max(1, 2 * n)
                    return a + delta if b >= a else a - delta

                expected[16 + lerp(y, yy) * width + lerp(x, xx)] = color
            im.mem[area] = blank
            line = BASE + 0x20000
            struct.pack_into("<4i", im.mem, line, x, y, xx, yy)
            steps += im.call("AM_drawFline", line, color)
            assert im.mem[area] == expected, (x, y, xx, yy)
            tests += 1
    return dict(cases=tests, instructions=steps)


def walls(im):
    rng = random.Random(961)
    steps = 0
    cap = 320
    # Plane top and bottom have one byte of leading padding each.
    ceil, floor, masked, lights = [BASE + i * 1024 for i in range(4)]
    for name in ("toptexture", "bottomtexture", "midtexture"):
        im.word(name, 0)
    for name, value in (
        ("ceilingplane", ceil),
        ("floorplane", floor),
        ("maskedtexturecol", masked),
        ("walllights", lights),
    ):
        im.word(name, value)
    struct.pack_into("<48I", im.mem, lights, *range(0x100, 0x130))
    cases = 512
    for j in range(cases):
        start, end = [
            (0, 0),
            (1, 0),
            (319, 320),
            (0, 320),
            (0, 1),
            (10, 22),
            (311, 320),
            (5, 319),
        ][j % 8]
        mc, mf, tex, mask = [(j >> i) & 1 for i in range(3, 7)]
        top, bottom = [
            rng.randint(-40, 240) * 4096 + rng.choice([0, 1, 4095]) for _ in range(2)
        ]
        ts, bs = [rng.randint(-400, 400) for _ in range(2)]
        scale = rng.choice([1, 4095, 4096, 47 << 12, 48 << 12, 1 << 22])
        inc = rng.randrange(20)
        settings = dict(
            rw_x=start,
            rw_stopx=end,
            markceiling=mc,
            markfloor=mf,
            segtextured=tex,
            maskedtexture=mask,
            topfrac=top,
            bottomfrac=bottom,
            topstep=ts,
            bottomstep=bs,
            rw_scale=scale,
            rw_scalestep=inc,
            rw_centerangle=0,
            rw_distance=0,
            rw_offset=-3 * 65536,
            dc_x=0,
            dc_colormap=0,
            dc_iscale=0,
        )
        for name, value in settings.items():
            im.word(name, value)
        cm = [rng.randint(-1, 199) for _ in range(cap)]
        fm = [rng.randint(0, 200) for _ in range(cap)]

        def clip(name, values):
            struct.pack_into("<320h", im.mem, im.symbols[name], *values)

        clip("ceilingclip", cm)
        clip("floorclip", fm)
        region = slice(BASE - 16, lights)
        expected = bytearray([SENTINEL]) * (lights - BASE + 16)
        im.mem[region] = expected
        for x in range(start, end):
            low, high = cm[x] + 1, fm[x] - 1
            first = max(low, (top + 4095) // 4096)
            last = min(high, bottom // 4096)

            def plane(p, a, b):
                if a <= b:
                    expected[16 + p - BASE + 21 + x] = a
                    expected[16 + p - BASE + 343 + x] = b

            if mc:
                plane(ceil, low, min(first - 1, high))
                cm[x] = first - 1
            if mf:
                plane(floor, max(last + 1, low), high)
                fm[x] = last + 1
            if mask:
                struct.pack_into(
                    "<h", expected, 16 + masked - BASE + 2 * x, -3 if tex else 0
                )
            if tex:
                settings.update(
                    dc_colormap=0x100 + min(scale >> 12, 47),
                    dc_x=x,
                    dc_iscale=MASK // scale,
                )
            top += ts
            bottom += bs
            scale += inc
        settings.update(
            rw_x=max(start, end), topfrac=top, bottomfrac=bottom, rw_scale=scale
        )
        steps += im.call("R_RenderSegLoop")
        for name, value in settings.items():
            assert im.cpu.rd32(im.symbols[name]) == value & MASK, (j, name)
        for name, values in (("ceilingclip", cm), ("floorclip", fm)):
            assert struct.unpack_from("<320h", im.mem, im.symbols[name]) == tuple(
                values
            ), (j, name)
        assert im.mem[region] == expected, j
    return dict(cases=cases, instructions=steps)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    results = {}
    for v in ("gcc10", "ir20", "tuned"):
        im = Image(out / f"{v}.168.1.json.elf")
        results[v] = {"AM_drawFline": lines(im), "R_RenderSegLoop": walls(im)}
        print(v, results[v])
    (out / "direct-tune.json").write_text(json.dumps(results, indent=2) + "\n")
