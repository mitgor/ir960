"""Probe the linked renderer, including every tail length and both sector paths."""

import itertools
import json
import struct
import sys
from pathlib import Path

from experiments.next.direct import BASE, MASK, Probe, tests


def spans(p):
    # Distinct byte patterns catch a bad stride or duplicated column even
    # when the x argument itself is correct.
    plane = p.symbols["visplanes"]
    p.word("ds_p", p.symbols["drawsegs"])
    p.word("lastopening", p.symbols["openings"])
    p.word("lastvisplane", plane + 664)
    p.word("skyflatnum", 1)
    p.word("flattranslation", BASE)
    p.put(BASE, 10)
    calls = []
    p.hook("W_CacheLumpNum", lambda c: c.r.__setitem__(16, BASE + 512))
    p.hook("W_ReleaseLumpNum", lambda c: calls.append(c.r[16]))
    p.hook("R_MakeSpans", lambda c: calls.append(tuple(c.r[16:21])))
    for width in range(1, 321):
        lo = (width * 19) % (321 - width)
        end = lo + width
        p.put(plane, -256, 0, 64, lo, end - 1)
        top = bytearray((i * 13) % 80 for i in range(322))
        bottom = bytes(100 + (i * 17) % 99 for i in range(322))
        p.mem[plane + 20 : plane + 664] = top + bottom
        calls.clear()
        p.call("R_DrawPlanes")
        top[lo] = top[end + 1] = 255
        assert calls == [
            (x, top[x], bottom[x], top[x + 1], bottom[x + 1])
            for x in range(lo, end + 1)
        ] + [10], width
    return 320


def masked_sprites(p):
    # Traverse several segments after calling out with a clipped range.
    seg = p.symbols["drawsegs"]
    p.word("viewheight", 200)
    calls = []
    p.hook("R_DrawVisSprite", lambda c: calls.append(tuple(c.r[16:19])))
    p.hook("R_RenderMaskedSegRange", lambda c: calls.append(tuple(c.r[16:19])))
    p.hook("R_PointOnSegSide", lambda c: c.r.__setitem__(16, 0))
    p.put(BASE + 36, 128)
    intervals = [(0, 8), (2, 60), (60, 200), (150, 319), (319, 319)]
    for i, (a, b) in enumerate(intervals):
        p.put(seg + 48 * i, BASE + 512, a, b, 64, 256, 0, 0, 0, 0, 0, 0, BASE + 1024)
    p.word("ds_p", seg + 48 * len(intervals))
    for left, right in intervals:
        p.put(BASE + 8, left, right)
        calls.clear()
        p.call("R_DrawSprite", BASE)
        assert calls == [
            (seg + 48 * i, max(left, a), min(right, b))
            for i, (a, b) in reversed(list(enumerate(intervals)))
            if a <= right and b >= left
        ] + [(BASE, left, right)]
    return len(intervals)


def two_sided(p):
    line, side, ld, front, back, tex, height, v1, v2 = range(BASE, BASE + 9 * 128, 128)
    p.put(line, v1, v2, 0, 0, side, ld)
    unit = 65536
    p.put(front, -unit, unit)
    p.put(tex, 1)
    p.put(height, unit)
    seg = p.symbols["drawsegs"]
    opening = p.symbols["openings"]
    for k, v in dict(
        curline=line,
        frontsector=front,
        backsector=back,
        texturetranslation=tex,
        textureheight=height,
        viewwidth=320,
        viewz=0,
        fixedcolormap=1,
        skyflatnum=99,
    ).items():
        p.word(k, v)
    p.hook("R_PointToDist", lambda c: c.r.__setitem__(16, unit))
    p.hook("R_ScaleFromGlobalAngle", lambda c: c.r.__setitem__(16, unit // 2))
    # The specialized wall caller supplies a relative angle directly.
    if "next_scale" in p.symbols:
        p.hook("next_scale", lambda c: c.r.__setitem__(16, unit // 2))
    p.hook("R_CheckPlane", lambda c: None)
    p.hook("R_RenderSegLoop", lambda c: None)
    cases = 0
    for (floor, ceil), masked in itertools.product(
        [(-1, 1), (-2, 1), (-1, 2), (-2, 2), (1, 3), (-3, -1), (0, 1), (-1, 0)], (0, 1)
    ):
        p.put(back, floor * unit, ceil * unit)
        p.put(side + 12, masked)
        p.word("lastopening", opening)
        p.word("ds_p", seg)
        p.call("R_StoreWallRange", 3, 11)
        bits, bs, ts, top, bottom, texture = struct.unpack_from("<6I", p.mem, seg + 24)
        bot_flag = masked or floor < -1 or floor > 0
        top_flag = masked or ceil > 1 or ceil < 0
        assert bits == (int(bot_flag) | (int(top_flag) << 1)), (
            floor,
            ceil,
            masked,
            bits,
        )
        if bot_flag:
            assert bs == ((-unit) & MASK if floor < -1 and ceil > -1 else 0x7FFFFFFF)
        if top_flag:
            assert ts == (unit if ceil > 1 and floor < 1 else 0x80000000)
        assert bool(top) == bool(top_flag) and bool(bottom) == bool(bot_flag)
        assert texture == (opening - 6 if masked else 0)
        assert p.get("ds_p") == seg + 48
        cases += 1
    return cases


def check(elf):
    checks = dict(
        tests, span_widths=spans, masked_sprites=masked_sprites, two_sided=two_sided
    )
    return {name: test(Probe(elf)) for name, test in checks.items()}


if __name__ == "__main__":
    out = Path(sys.argv[1])
    counts = {}
    for v in ("gcc30", "fourcc", "opt"):
        counts[v] = check(out / f"{v}.2000.1.json.elf")
        print(v, counts[v])
        assert counts[v] == counts["gcc30"]
    (out / "direct-four.json").write_text(json.dumps(counts, indent=2) + "\n")
