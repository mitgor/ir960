"""Differential checks against the previous linked renderer."""

from pathlib import Path
import struct
import random
import sys
import json
from itertools import product
from experiments.median.probes import setup, LIGHT, AREA, BASE
from experiments.jt.sprint.probes import verify


def scales(images):
    rng = random.Random(960)
    for i in range(1600):
        angle = rng.getrandbits(32)
        normal = rng.getrandbits(32)
        view = rng.getrandbits(32)
        projection = rng.choice([80 << 16, 160 << 16, (80 << 16) + 13, 0, 65535])
        distance = rng.choice(
            [
                0,
                1,
                -1,
                65536,
                rng.randrange(1 << 31),
                rng.randrange(-(1 << 30), 1 << 30),
            ]
        )
        shift = i % 2
        results = []
        for p in images:
            for k, value in dict(
                viewangle=view,
                rw_normalangle=normal,
                projection=projection,
                rw_distance=distance,
                detailshift=shift,
            ).items():
                p.word(k, value)
            results.append(p.result("R_ScaleFromGlobalAngle", angle))
        assert results[0] == results[1], (
            i,
            results,
            angle,
            projection,
            view,
            normal,
            distance,
        )
    return i + 1


def clips(p):
    for k, value in dict(
        colfunc=p.symbols["R_DrawColumnLow"],
        basecolfunc=p.symbols["R_DrawColumnLow"],
        ir_wall_live=LIGHT,
        centery=84,
        centeryfrac=84 << 16,
        mfloorclip=BASE + 4200,
        mceilingclip=BASE + 4900,
        detailshift=1,
    ).items():
        p.word(k, value)
    for addr, val in ((BASE + 4200, 168), (BASE + 4900, -1)):
        struct.pack_into("<160h", p.mem, addr, *([val] * 160))


def state(p):
    return p.mem[AREA], tuple(
        p.get(k)
        for k in (
            "dc_x",
            "dc_yl",
            "dc_yh",
            "dc_source",
            "dc_iscale",
            "dc_texturemid",
            "dc_colormap",
            "spryscale",
            "sprtopscreen",
        )
    )


def sprites(images):
    vis = BASE + 1024
    for p in images:
        clips(p)
        p.hook("W_CacheLumpNum", lambda c: c.r.__setitem__(16, patch))
    count = 0
    for off, scale, flip, origin, light in product(
        range(4), (65536, 32768, 250000), (0, 1), (12, 80, 88), (0, 3)
    ):
        patch = BASE + 128 + off
        states = []
        for p in images:
            p.mem[AREA] = bytes([203]) * 64032
            p.put(patch, 8, 0, *[64 + 48 * x for x in range(8)])
            for j in range(8):
                addr = patch + 64 + 48 * j
                col = (
                    bytes([0, 14, 0])
                    + bytes(range(j, j + 14))
                    + bytes([0, 22, 10, 0])
                    + bytes(range(j, j + 10))
                    + bytes([0, 255])
                )
                p.mem[addr : addr + len(col)] = col
            p.put(vis + 8, 15, 18)
            p.put(
                vis + 32,
                (7 << 16) if flip else 0,
                scale,
                (-2 if flip else 2) << 16,
                origin << 16,
                5,
                LIGHT + 256 * light,
                0,
            )
            p.call("R_DrawVisSprite", vis, 15, 18)
            states.append(state(p))
            assert p.get("colfunc") == p.symbols["R_DrawColumnLow"]
        assert states[0] == states[1], (
            off,
            scale,
            flip,
            origin,
            light,
            states[0][1],
            states[1][1],
        )
        count += 1
    return count


def points(images):
    rng = random.Random(960)
    for i in range(1024):
        x, y = (rng.randrange(-(2**30), 2**30) for _ in range(2))
        if i < 256:
            x, y = i * 512, i * 511
        a, b = [p.result("R_PointToDist", x, y) for p in images]
        assert a == b, (x, y, a, b)
    return i + 1


def planes(images):
    rng = random.Random(123)
    for i in range(256):
        a, b = sorted(rng.sample(range(320), 2))
        c, d = sorted(rng.sample(range(320), 2))
        states = []
        for p in images:
            base = p.symbols["visplanes"]
            p.mem[base : base + 2000] = bytes([179]) * 2000
            p.word("lastvisplane", base)
            p.word("skyflatnum", 42)
            pl = p.result("R_FindPlane", 124, 42 if i % 2 else 1, 70)
            assert pl == p.result("R_FindPlane", 124, 42 if i % 2 else 1, 70) == base
            p.call("R_CheckPlane", pl, a, b)
            if i % 3:
                p.mem[pl + 21 + a : pl + 22 + b] = bytes([3]) * (b - a + 1)
            other = p.result("R_CheckPlane", pl, c, d)
            states.append(
                (other - base, p.get("lastvisplane") - base, p.mem[base : base + 2000])
            )
        assert states[0] == states[1], (i, a, b, c, d)
    return i + 1


def ranges(images):
    ds = BASE + 512
    cur = ds + 128
    side, line, front, back, v1, v2, cols = [ds + i * 64 for i in range(3, 10)]
    for p in images:
        clips(p)
        p.put(ds, cur, 3, 7, 65536, 65536, 712, 0, 0, 0, BASE + 4900, BASE + 4200, cols)
        p.put(cur, v1, v2, 0, 0, side, line, front, back)
        p.put(side, 0, 7, 0, 1)
        p.put(v1, 3, 5)
        p.put(back, 25, 32 << 16)
        p.word("texturetranslation", BASE + 3200)
        p.put(BASE + 3204, 3)
        p.word("textureheight", BASE + 3300)
        p.put(BASE + 3312, 48 << 16)
        p.word("viewz", 1 << 16)
        p.put(p.symbols["scalelight"], *[LIGHT + (i % 32) * 256 for i in range(768)])
        # Four posts, three distinct lumps. Include a repeated lump
        # at a different offset and a composite between cache hits.
        for i in range(4):
            addr = BASE + 3500 + 16 * i
            p.mem[addr : addr + 12] = bytes([1, 7, 0, 1, 2, 3, 4, 5, 6, 7 + i, 0, 255])
        p.word("texturewidthmask", BASE + 5600)
        p.put(BASE + 5612, 3)
        p.word("texturecolumnofs", BASE + 5700)
        p.put(BASE + 5712, BASE + 5750)
        struct.pack_into("<4H", p.mem, BASE + 5750, 3, 19, 35, 51)
        p.put(BASE + 5812, BASE + 5850)
        p.hook(
            "R_GetColumn",
            lambda c: c.r.__setitem__(16, BASE + 3503 + (c.r[17] & 3) * 16),
        )
    count = 0
    for flags, light, point, fixed, end, lumps in product(
        (0, 16),
        (-20, 110, 400),
        ((3, 8), (7, 5), (5, 8)),
        (0, LIGHT),
        (2, 7),
        (None, (2, 2, 2, 2), (2, 2, 0, 2), (3, 2, 1, -1)),
    ):
        states = []
        for p in images:
            p.mem[AREA] = bytes([203]) * 64032
            p.word("texturecolumnlump", BASE + 5800 if lumps else 0)
            if lumps:
                struct.pack_into("<4h", p.mem, BASE + 5850, *lumps)
            p.put(front, 0, 29 << 16, 0, light)
            p.put(v2, *point)
            p.put(line + 16, flags)
            p.word("fixedcolormap", fixed)
            struct.pack_into("<8h", p.mem, cols, 0, 0, 0, 0, 32767, 1, 2, 3)
            p.call("R_RenderMaskedSegRange", ds, 3, end)
            states.append(
                (
                    state(p),
                    p.mem[cols : cols + 16],
                    p.get("walllights") - p.symbols["scalelight"],
                )
            )
        assert states[0] == states[1], (
            flags,
            light,
            point,
            fixed,
            end,
            states[0][0][1],
            states[1][0][1],
        )
        count += 1
    return count


def repeats(images):
    # Cover every run length through 200 plus the 32-pixel boundary that
    # used to require clipping. Compare the entire guarded framebuffer.
    count = 0
    for p in images:
        clips(p)
        p.word("dc_source", BASE)
        p.word("dc_yl", 0)
        p.word("dc_x", 8)
        p.word("dc_colormap", LIGHT)
    for n, step, length in product(
        range(1, 201), (1, 327, 2047, 2048, 11264), (0, 128)
    ):
        for p in images:
            p.mem[AREA] = bytes([203]) * 64032
            p.word("dc_yh", n - 1)
            p.word("dc_iscale", step)
            p.word("dc_texturemid", (84 * step) + 0x2000)
            p.word("dc_postlength", length)
            p.call("R_DrawColumnLow")
        assert images[0].mem[AREA] == images[1].mem[AREA], (n, step, length)
        count += 1
    return count


def check(old, new):
    images = [setup(old), setup(new)]
    return dict(
        columns=verify(new),
        scales=scales(images),
        sprites=sprites(images),
        points=points(images),
        planes=planes(images),
        ranges=ranges(images),
        repeats=repeats(images),
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    trial = sys.argv[2] if len(sys.argv) > 2 else "1"
    results = check(
        root / "sprint.640.1.json.elf", root / f"compact.640.{trial}.json.elf"
    )
    print(results)
    (root / "checked.json").write_text(json.dumps(results, indent=2) + "\n")
