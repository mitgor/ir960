"""Check linked i960 functions against small independent reference models."""

import itertools
import json
import random
import struct
import sys
from pathlib import Path

from experiments.tune.direct import BASE, MASK, SENTINEL
from experiments.tune.direct import Image as LinkedImage

UNIT = 1 << 16


class Image(LinkedImage):
    def call(self, name, *args):
        # Enter through a caller so ret restores the caller's stack even
        # when the callee (GCC clipper) allocates its own 16-byte frame.
        entry = BASE - 64
        struct.pack_into(
            "<III", self.mem, entry, 0x86003000, self.symbols[name], 0x0A000000
        )
        self.symbols["test_caller"] = entry
        return super().call("test_caller", *args)


def signed(x):
    return ((x + (1 << 31)) & MASK) - (1 << 31)


def multiply(a, b):
    return signed(signed(a) * signed(b) >> 16)


def clip(points, offset):
    """Integer intersections, with truncation toward zero at each crossing."""
    a, b = points
    for axis, limit in enumerate((320, 200)):
        if max(a[axis], b[axis]) < 0 or min(a[axis], b[axis]) > limit:
            return False, None
    xy = [[x + offset, 200 - y - offset] for x, y in points]

    def side(p):
        x, y = p
        return (y < 0, y >= 200, x >= 320, x < 0)

    for _ in range(10):
        first, second = map(side, xy)
        if any(u and v for u, v in zip(first, second)):
            return False, xy
        if not any(first + second):
            return True, xy
        index = 0 if any(first) else 1
        edge = (first if index == 0 else second).index(True)
        axis = int(edge < 2)
        other = 1 - axis
        # The bottom intersection uses height before clamping to the last row.
        bound = (0, 200, 319, 0)[edge]
        start, end = xy
        pos = start[other] + int(
            (end[other] - start[other])
            * (bound - start[axis])
            / (end[axis] - start[axis])
        )
        xy[index][axis] = min(bound, 199) if axis else bound
        xy[index][other] = pos
    raise AssertionError("clipping did not converge")


def lines(im):
    for k, v in dict(
        m_x=0,
        m_x2=320 * UNIT,
        m_y=0,
        m_y2=200 * UNIT,
        scale_mtof=UNIT,
        f_h=200,
        f_w=320,
    ).items():
        im.word(k, v)
    points = list(
        itertools.product(
            (-32, -1, 0, 1, 160, 319, 320, 321, 352),
            (-32, -1, 0, 1, 100, 199, 200, 201, 232),
        )
    )
    n = passed = 0
    for pair in itertools.product(points, repeat=2):
        offset = (0, 0, 9, -7)[n % 4]
        im.word("f_x", offset)
        im.word("f_y", -offset)
        flag, out = clip(pair, offset)
        expected = bytearray([SENTINEL]) * 80
        struct.pack_into("<4i", expected, 16, *(v * UNIT for p in pair for v in p))
        area = slice(BASE - 16, BASE + 64)
        im.mem[area] = expected
        im.call("AM_clipMline", BASE, BASE + 32)
        assert im.cpu.r[16] == flag, (pair, offset, flag)
        if out is not None:
            struct.pack_into("<4i", expected, 48, *(v for p in out for v in p))
        assert im.mem[area] == expected, (
            pair,
            offset,
            out,
            struct.unpack_from("<4i", im.mem, BASE + 32),
        )
        n += 1
        passed += int(flag)
    return dict(cases=n, accepted=passed, rejected=n - passed)


def put(im, name, i, v):
    struct.pack_into("<I", im.mem, im.symbols[name] + 4 * i, v & MASK)


def spans(im):
    rng = random.Random(960)
    src, cmap, row = BASE, BASE + 4096, BASE + 8192
    tex = bytes(rng.randrange(256) for _ in range(4096))
    colors = bytes(rng.randrange(256) for _ in range(256))
    im.mem[src : src + 4096] = tex
    im.mem[cmap : cmap + 256] = colors
    im.word("ds_source", src)
    im.word("ds_colormap", cmap)
    # Only in the direct harness, simulate a returning I_Error that changes
    # every checked word and destroys all caller-saved argument registers.
    hook = im.cpu.hook_base
    errors = []

    def recover(cpu):
        errors.append(tuple(signed(v) for v in cpu.r[17:20]))
        cpu.r[16:24] = [0xDEADBEEF] * 8
        for key, v in zip(("ds_x1", "ds_x2", "ds_y"), (3, 14, 73)):
            im.word(key, v)

    im.cpu.hooks[hook] = recover
    struct.pack_into("<II", im.mem, im.symbols["I_Error"], 0x84003000, hook)
    invalid = [(-1, 5, 0), (7, 5, 1), (3, 320, 20), (11, 13, -1), (8, 9, 201)]
    for j in range(512 + len(invalid)):
        bad = j >= 512
        start = rng.randrange(160)
        x1, x2, y = (
            invalid[j - 512]
            if bad
            else (start, rng.randrange(start, 160), rng.randrange(200))
        )
        if j == 0:
            x1, x2, y = 0, 159, 0
        if j == 1:
            x1, x2, y = 159, 159, 199
        for key, v in zip(("ds_x1", "ds_x2", "ds_y"), (x1, x2, y)):
            im.word(key, v)
        left, right, scan = (3, 14, 73) if bad else (x1, x2, y)
        put(im, "ylookup", scan, row)
        put(im, "columnofs", 2 * left, 2 * left)
        values = [rng.getrandbits(32) for _ in range(4)]
        for key, v in zip(("ds_xfrac", "ds_yfrac", "ds_xstep", "ds_ystep"), values):
            im.word(key, v)

        def pack(x, y):
            return (((x >> 6) & 65535) << 16) | ((y >> 6) & 65535)

        pos, delta = pack(*values[:2]), pack(*values[2:])
        area = slice(row - 16, row + 336)
        expected = bytearray([SENTINEL]) * 352
        im.mem[area] = expected
        for x in range(left, right + 1):
            index = (pos >> 26) + ((pos >> 10) & 63) * 64
            expected[16 + 2 * x] = expected[17 + 2 * x] = colors[tex[index]]
            pos = (pos + delta) & MASK
        im.call("R_DrawSpanLow")
        assert im.mem[area] == expected, j
        assert im.cpu.rd32(im.symbols["ds_x1"]) == left * 2
        assert im.cpu.rd32(im.symbols["ds_x2"]) == right * 2
    assert errors == invalid, errors
    return dict(cases=512 + len(invalid), returning_error=len(errors))


def planes(im):
    rng = random.Random(961)
    callback = im.cpu.hook_base + 4
    calls = []
    im.cpu.hooks[callback] = lambda cpu: calls.append(cpu.steps)
    im.word("spanfunc", callback)
    im.word("viewheight", 200)
    im.word("viewwidth", 320)
    im.word("finecosine", im.symbols["finesine"] + 2048 * 4)
    im.word("planezlight", BASE)
    struct.pack_into("<128I", im.mem, BASE, *range(0x1000, 0x1080))

    def read(name, i=0):
        return im.cpu.rd32(im.symbols[name] + 4 * i)

    for j in range(512):
        y = rng.randrange(200)
        x1 = rng.randrange(320)
        x2 = rng.randrange(x1, 320)
        height = rng.randint(1, 128) * UNIT
        angle, offset, vx, vy = [rng.getrandbits(32) for _ in range(4)]
        idx = ((angle + offset) & MASK) >> 19
        fixed = 0x2000 if j % 4 >= 2 else 0
        sx, sy = [rng.randint(-UNIT, UNIT) for _ in range(2)]
        slope, scale = [rng.randint(1, 2 * UNIT) for _ in range(2)]
        for k, v in dict(
            planeheight=height,
            viewangle=angle,
            viewx=vx,
            viewy=vy,
            basexscale=sx,
            baseyscale=sy,
            fixedcolormap=fixed,
        ).items():
            im.word(k, v)
        put(im, "xtoviewangle", x1, offset)
        put(im, "yslope", y, slope)
        put(im, "distscale", x1, scale)
        hit = j % 2 == 0
        cache = ("cachedheight", "cacheddistance", "cachedxstep", "cachedystep")
        before = [
            height if hit else 0,
            rng.choice([0, 1, 127 << 20, 128 << 20, -1]),
            rng.getrandbits(32),
            rng.getrandbits(32),
        ]
        for key, v in zip(cache, before):
            put(im, key, y, v)
        distance = before[1] if hit else multiply(height, slope)
        dx, dy = before[2:] if hit else (multiply(distance, sx), multiply(distance, sy))
        length = multiply(distance, scale)
        light = min((signed(distance) >> 20) & MASK, 127)
        expected = dict(
            ds_xstep=dx,
            ds_ystep=dy,
            ds_x1=x1,
            ds_x2=x2,
            ds_y=y,
            ds_colormap=fixed or (0x1000 + light),
            ds_xfrac=vx + multiply(read("finesine", idx + 2048), length),
            ds_yfrac=-signed(vy) - multiply(read("finesine", idx), length),
        )
        im.call("R_MapPlane", y, x1, x2)
        for key, v in expected.items():
            assert read(key) == v & MASK, (j, key, read(key), v & MASK)
        for key, v in zip(cache, (height, distance, dx, dy)):
            assert read(key, y) == v & MASK, (j, key)
        assert len(calls) == j + 1
    return dict(cases=len(calls), hits=256, misses=256)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    results = {}
    for v in ("gcc20", "seven", "tuned", "final"):
        elf = out / f"{v}.2000.1.json.elf"
        results[v] = {}
        for name, run in (
            ("AM_clipMline", lines),
            ("R_DrawSpanLow", spans),
            ("R_MapPlane", planes),
        ):
            results[v][name] = run(Image(elf))
            print(v, name, results[v][name])
    (out / "direct-three.json").write_text(json.dumps(results, indent=2) + "\n")
