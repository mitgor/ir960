"""Independent data and event checks for the actual linked engine entry points."""

import itertools
import json
import random
import struct
import sys
from pathlib import Path

from experiments.four.direct import check
from experiments.next.direct import BASE, Probe
from experiments.three.direct import lines, planes, put, signed, spans
from experiments.tune.direct import walls


def copies(p, trace, extra=()):
    src, dst = BASE + 512, BASE + 2048
    data = bytes(i % 251 for i in range(512))
    p.mem[src : src + 512] = data
    accesses = []
    if trace:
        p.cpu.trace_memory = lambda op, addr: accesses.append((op, addr))
    widths = {
        0x80: 1,
        0x82: 1,
        0x88: 2,
        0x8A: 2,
        0x90: 4,
        0x92: 4,
        0x98: 8,
        0x9A: 8,
        0xB0: 16,
        0xB2: 16,
    }
    cases = 0
    for a, b, n in itertools.product(
        range(16), range(16), [*range(34), *extra, 63, 64, 65, 127, 128, 129]
    ):
        p.mem[dst - 16 : dst + 176] = b"\xa5" * 192
        assert p.result("doom_nl_memcpy", dst + a, src + b, n) == dst + a
        assert p.mem[dst - 16 : dst + 176] == b"\xa5" * (16 + a) + data[
            b : b + n
        ] + b"\xa5" * (176 - a - n)
        if trace:
            pos = {0: src + b, 2: dst + a}
            for op, addr in accesses:
                size = widths[op]
                assert addr == pos[op & 2] and addr % size == 0, (a, b, n, addr)
                pos[op & 2] += size
            assert pos == {0: src + b + n, 2: dst + a + n}
            accesses.clear()
        cases += 1
    assert p.mem[src : src + 512] == data
    return cases


def columns(p):
    rng = random.Random(960)
    tex = bytes(rng.randrange(256) for _ in range(256))
    light = bytes(reversed(range(256)))
    p.mem[BASE : BASE + 512] = tex + light
    screen = BASE + 4096
    area = slice(screen - 16, screen + 64016)
    cases = 0
    for count, length, x in itertools.product(
        (0, 1, 2, 7, 8, 9, 16, 17, 99, 199, 200), (-1, 0, 1, 37, 128), (0, 7, 159)
    ):
        y = (200 - count) // 2
        step, mid = rng.getrandbits(32), rng.getrandbits(32)
        for k, v in dict(
            dc_x=x,
            dc_yl=y,
            dc_yh=y + count - 1,
            dc_source=BASE,
            dc_colormap=BASE + 256,
            dc_postlength=length,
            dc_iscale=step,
            dc_texturemid=mid,
            centery=100,
        ).items():
            p.word(k, v)
        put(p, "ylookup", y, screen + 320 * y)
        put(p, "columnofs", 2 * x, 2 * x)
        put(p, "columnofs", 2 * x + 1, 2 * x + 1)
        expected = bytearray([0xA5]) * 64032
        p.mem[area] = expected
        for i in range(count):
            index = signed(mid + (y + i - 100) * step) >> 16
            index = index & 127 if length <= 0 else min(length - 1, max(0, index))
            at = 16 + 320 * (y + i) + 2 * x
            expected[at : at + 2] = bytes([light[tex[index]]]) * 2
        p.call("R_DrawColumnLow")
        assert p.mem[area] == expected, (count, length, x)
        cases += 1
    return cases


def patches(p):
    screen = BASE + 4096
    area = slice(screen - 16, screen + 64016)
    p.word("dest_screen", screen)
    p.word("patchclip_callback", 0)
    p.hook("V_MarkRect", lambda c: None)
    for n in range(201):
        expected = bytearray([0xA5]) * 64032
        p.mem[area] = expected
        blob = bytearray(20)
        struct.pack_into("<4h", blob, 0, 3, 200, 2, 1)
        for x, posts in enumerate(([(0, n)], [], [(1, 3), (10, 8), (22, 0), (24, 17)])):
            struct.pack_into("<I", blob, 8 + 4 * x, len(blob))
            for top, count in posts:
                blob.extend((top, count, 0))
                for i in range(count):
                    v = (x + 17 * i + n) & 255
                    blob.append(v)
                    expected[16 + 317 + x + 320 * (top + i)] = v
                blob.append(0)
            blob.append(255)
        p.mem[BASE : BASE + len(blob)] = blob
        p.call("V_DrawPatch", 319, 1, BASE)
        assert p.mem[area] == expected, n
    return 201


def automap(p):
    # Check every colour branch, the all-map power, and a final hidden line.
    player, base = BASE + 512, BASE + 4096
    p.word("ir_am_plr", player)
    p.word("lines", base)
    p.word("lightlev", 7)
    events = []

    line_addresses = set()

    def draw(c):
        line_addresses.add(c.r[16])
        events.append((struct.unpack_from("<4I", p.mem, c.r[16]), c.r[17]))

    p.hook("AM_drawMline", draw)
    cases = 0
    for cheat, power in itertools.product((0, 1, 2), (0, 1)):
        p.word("cheating", cheat)
        p.put(player + 68, power)
        expected = []
        for i, (flags, kind) in enumerate(
            itertools.product((256, 384, 288, 0, 128), range(5))
        ):
            line = base + 64 * i
            a = base + 4096 + 64 * i
            coords = (i + 1, 2 * i + 1, 300 + i, 400 + i)
            p.put(a, *coords)
            p.put(line, a, a + 8)
            p.put(line + 16, flags + ((39 if kind == 1 else 0) << 16))
            p.put(a + 16, 0, 1)
            p.put(a + 24, int(kind == 2), int(kind == 3) + 1)
            p.put(line + 48, a + 16, a + 24 if kind else 0)
            if cheat or flags & 256:
                if flags & 128 and not cheat:
                    continue
                if kind == 0:
                    color = 183
                elif kind == 1:
                    color = 184
                elif flags & 32:
                    color = 183
                elif kind == 2:
                    color = 71
                elif kind == 3:
                    color = 238
                elif cheat:
                    color = 103
                else:
                    continue
            elif power and not flags & 128:
                color = 99
            else:
                continue
            expected.append((coords, color))
        events.clear()
        p.word("numlines", 25)
        p.call("AM_drawWalls")
        assert events == expected, (cheat, power, events[:3], expected[:3])
        # The private static must contain the final line, even when hidden.
        (address,) = line_addresses
        assert struct.unpack_from("<4I", p.mem, address) == coords
        events.clear()
        p.word("numlines", 0)
        p.call("AM_drawWalls")
        assert not events and struct.unpack_from("<4I", p.mem, address) == coords
        cases += 1
    return cases


def verify(elf, trace, extra=()):
    result = check(elf)
    for name, test in (
        ("AM_clipMline", lines),
        ("R_MapPlane", planes),
        ("R_DrawSpanLow", spans),
        ("R_RenderSegLoop", walls),
    ):
        result[name] = test(Probe(elf))["cases"]
    for name, test in (
        ("AM_drawWalls", automap),
        ("R_DrawColumnLow", columns),
        ("V_DrawPatch", patches),
    ):
        result[name] = test(Probe(elf))
    result["doom_nl_memcpy"] = copies(Probe(elf), trace, extra)
    return result


if __name__ == "__main__":
    out = Path(sys.argv[1])
    direct = {}
    for v in ("cross", "prior", "gcc30"):
        direct[v] = verify(out / f"{v}.168.1.json.elf", v == "cross")
        assert direct[v] == direct["cross"]
        print(v, sum(direct[v].values()), "linked checks passed")
    (out / "renderer.json").write_text(json.dumps(direct, indent=2) + "\n")
