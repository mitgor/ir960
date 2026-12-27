"""Linked regression tests for the six renderer changes."""

import json
import struct
import sys
from itertools import product
from pathlib import Path

from experiments.next.direct import BASE, MASK, Probe
from experiments.pairs.direct import run


def transitions(p):
    # A row entering a plane starts at x. Leaving it emits [start, x-1].
    bounds = [(0, 0), (0, 199), (3, 5), (5, 6), (199, 199), (255, 0)]
    start = p.symbols["spanstart"]
    events = []
    p.hook("R_MapPlane", lambda c: events.append(tuple(c.r[16:19])))
    for (a, b), (c, d) in product(bounds, repeat=2):
        before, after = set(range(a, b + 1)), set(range(c, d + 1))
        events.clear()
        p.put(start, *([7] * 200))
        p.call("R_MakeSpans", 13, a, b, c, d)
        assert sorted(events) == [(y, 7, 12) for y in sorted(before - after)]
        assert list(struct.unpack_from("<200I", p.mem, start)) == [
            13 if y in after - before else 7 for y in range(200)
        ]
    return len(bounds) ** 2


def posts(p):
    # A post list can be empty, clipped, or contain zero-length posts.
    unit = 65536
    ceil, floor = BASE + 1024, BASE + 2048
    p.word("dc_x", 3)
    p.word("mceilingclip", ceil)
    p.word("mfloorclip", floor)
    events = []
    fields = ("dc_yl", "dc_yh", "dc_source", "dc_texturemid", "dc_postlength")

    def draw(cpu):
        events.append(tuple(p.get(name) for name in fields))
        cpu.r[16:24] = [0xBAD] * 8

    p.word("colfunc", p.hook(None, draw))
    count = 0
    for top, scale, (lo, hi), runs in product(
        (-unit - 1, 0, unit + 1),
        (unit // 2, unit, 3 * unit),
        ((-1, 200), (2, 8), (9, 10)),
        ((), ((0, 2), (3, 0), (4, 5), (11, 4))),
    ):
        struct.pack_into("<h", p.mem, ceil + 6, lo)
        struct.pack_into("<h", p.mem, floor + 6, hi)
        p.word("sprtopscreen", top & MASK)
        p.word("spryscale", scale)
        p.word("dc_texturemid", 123)
        expected = []
        addr = BASE
        for offset, length in runs:
            p.mem[addr : addr + 2] = bytes([offset, length])
            first = max(lo + 1, (top + offset * scale + unit - 1) // unit)
            last = min(hi - 1, (top + (offset + length) * scale - 1) // unit)
            if first <= last and length:
                expected.append(
                    (first, last, addr + 3, (123 - offset * unit) & MASK, length)
                )
            addr += length + 4
        p.mem[addr] = 255
        events.clear()
        p.call("R_DrawMaskedColumn", BASE)
        assert events == expected, (events, expected)
        assert p.get("dc_texturemid") == 123 and p.get("dc_postlength") == 0
        count += 1
    return count


def cache_hits(p):
    info, wad, cache = BASE, BASE + 256, BASE + 512
    p.word("numlumps", 2)
    p.word("lumpinfo", info)
    p.put(info + 36, wad, 77, 42, cache)
    p.put(wad + 4, 0)
    errors = []
    p.hook("I_Error", lambda c: errors.append(c.r[16]))
    count = 0
    for ident, owner, tag in product((0, 0x1D4A11), (0, info + 48), (1, 6, 7, 8)):
        p.put(cache - 20, owner, 0, ident)
        errors.clear()
        assert p.result("W_CacheLumpNum", 1, tag) == cache
        assert p.cpu.rd32(cache - 16) == tag
        assert len(errors) == (ident == 0) + (owner == 0 and tag >= 7)
        count += 1
    return count


def extra(out, variants):
    data = {}
    for variant in variants:
        elf = out / f"{variant}.168.1.json.elf"
        cases = {
            test.__name__: test(Probe(elf)) for test in (transitions, posts, cache_hits)
        }
        data[variant] = cases
        print(variant, sum(cases.values()), "additional checks passed")
    (out / "extra.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    variants = ("pairs", "views", "gcc30")
    run(directory, variants)
    extra(directory, variants)
