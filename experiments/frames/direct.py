"""Linked tests for the opaque cache and draw paths."""

import json
import struct
import sys
from pathlib import Path

from experiments.frames.opaque import LIMIT, PLANES
from experiments.next.direct import Probe, BASE
from experiments.pairs.direct import run
from experiments.views.direct import extra


def opaque(p):
    """Two solid wall tiers under a single plane, with a HUD canary."""
    screen, plane = BASE + 4096, p.symbols["visplanes"]
    settings = dict(
        I_VideoBuffer=screen,
        viewwidth=160,
        viewheight=168,
        detailshift=1,
        colfunc=p.symbols["R_DrawColumnLow"],
        spanfunc=p.symbols["R_DrawSpanLow"],
        ds_p=p.symbols["drawsegs"],
        lastopening=p.symbols["openings"],
        lastvisplane=plane + 664,
        numflats=2,
        skyflatnum=99,
        flattranslation=BASE,
        segtextured=1,
        rw_scale=65536,
        topfrac=4096,
        bottomfrac=167 * 4096,
        walllights=BASE + 512,
        ylookup=screen,
    )
    for k, v in settings.items():
        p.word(k, v)
    p.put(BASE, 3)
    p.put(plane, 123, 0, 64, 0, 159)
    calls = []

    def column(cpu):
        x = p.get("dc_x")
        calls.append(x)
        at = screen + 2 * x
        assert p.get("dc_yh") < 168
        for y in range(p.get("dc_yl"), p.get("dc_yh") + 1):
            p.mem[at + 320 * y : at + 320 * y + 2] = bytes([p.get("dc_source")]) * 2

    def flat(cpu):
        y, x1, x2 = cpu.r[16:19]
        p.mem[screen + 320 * y + 2 * x1 : screen + 320 * y + 2 * x2 + 2] = bytes(
            [p.get("ds_source")]
        ) * (2 * (x2 - x1 + 1))

    p.hook("R_GetColumn", lambda c: None)
    p.hook("R_DrawColumnLow", column)
    p.hook("W_CacheLumpNum", lambda c: None)
    p.hook("W_ReleaseLumpNum", lambda c: None)
    p.hook("R_MapPlane", flat)

    count = 0

    def draw(hit=False, texture=2, stop=160, hole=False, raised=False):
        nonlocal count
        count += 1
        p.word("framecount", count)
        p.word("topfrac", 8192 if hole else 4096)
        start = p.get("ir_hits")
        calls.clear()
        guard = slice(screen - 16, screen + 64016)
        p.mem[guard] = bytes([123]) * 64032
        p.mem[plane + 20 : plane + 664] = bytes(644)
        if raised:
            p.mem[plane + 343 + 159] = 1
        struct.pack_into("<160h", p.mem, p.symbols["ceilingclip"], *([-1] * 160))
        struct.pack_into("<160h", p.mem, p.symbols["floorclip"], *([168] * 160))
        for lo, hi, tex in ((0, 80, 1), (80, stop, texture)):
            p.word("rw_x", lo)
            p.word("rw_stopx", hi)
            p.word("midtexture", tex)
            p.call("R_RenderSegLoop")
        p.call("R_DrawPlanes")
        assert p.get("ir_hits") == start + int(hit), count
        assert calls == ([] if hit else list(range(stop))), count
        expected = bytearray([123]) * 64032
        expected[16:336] = bytes([p.cpu.rd32(BASE)]) * 320
        for y in range(2 if hole else 1, 168):
            i = 16 + 320 * y
            expected[i : i + 160] = bytes([1]) * 160
            expected[i + 160 : i + 2 * stop] = bytes([texture]) * (2 * stop - 160)
        if raised:
            expected[654:656] = bytes([p.cpu.rd32(BASE)]) * 2
        assert p.mem[guard] == expected, count

    draw()
    draw()
    draw(True)
    draw(texture=4)  # drain 80 deferred columns and draw the changed tier
    draw()
    draw(True)
    p.put(BASE, 7)
    draw()  # animated flat
    draw()
    draw(True)
    draw(raised=True)  # last visible bottom byte
    draw()
    draw(True)
    draw(stop=159)  # shorter command stream
    draw(hole=True)
    draw(hole=True)
    assert p.get("ir_valid") == 0
    draw()
    draw(True)
    for k in ("viewx", "viewangle", "levelstarttic", "extralight", "fixedcolormap"):
        p.word(k, p.get(k) + 1)
        draw()
        draw()
        draw(True)
    # Beyond the snapshot capacity, the ordinary plane pass must run
    # after flushing every deferred column. The other planes are empty.
    for i in range(1, PLANES + 1):
        p.put(plane + 664 * i + 12, 1, 0)
    p.word("lastvisplane", plane + 664 * (PLANES + 1))
    draw()
    draw()
    assert p.get("ir_valid") == 0
    p.word("lastvisplane", plane + 664)
    draw()
    draw(True)
    # Force a full command buffer during capture. The next entry has
    # to draw immediately, leaving no partially valid snapshot.
    p.word("ir_mode", 1)
    p.word("ir_used", LIMIT)
    p.word("rw_x", 0)
    p.word("rw_stopx", 1)
    struct.pack_into("<h", p.mem, p.symbols["ceilingclip"], -1)
    struct.pack_into("<h", p.mem, p.symbols["floorclip"], 168)
    calls.clear()
    p.call("R_RenderSegLoop")
    assert calls == [0] and p.get("ir_mode") == 0 and p.get("ir_used") == LIMIT
    return count + 1


def tall_posts(p):
    # The bounded post path must select texels above 127 without wrapping.
    tex, light, screen = BASE, BASE + 4096, BASE + 16384
    p.mem[tex : tex + 256] = bytes(range(256))
    p.mem[light : light + 8192] = bytes(range(256)) * 32
    for name, value in dict(
        dc_x=0,
        dc_yl=0,
        centery=0,
        dc_postlength=255,
        dc_source=tex,
        dc_colormap=light,
        colormaps=light,
        ylookup=screen,
    ).items():
        p.word(name, value)
    p.put(p.symbols["columnofs"], 0, 1)
    cases = 0
    area = slice(screen - 16, screen + 64016)
    for start in ((127 << 16) + 65535, 180 << 16, 254 << 16):
        for step in (1, 5461, 11264, 11265, 65536):
            for height in (12, 15, 16, 17, 31, 32, 33, 199, 200):
                p.word("dc_texturemid", start)
                p.word("dc_iscale", step)
                p.word("dc_yh", height - 1)
                expected = bytearray([99]) * 64032
                p.mem[area] = expected
                for i in range(height):
                    at = 16 + i * 320
                    expected[at : at + 2] = (
                        bytes([min(254, (start + i * step) >> 16)]) * 2
                    )
                p.call("R_DrawColumnLow")
                assert p.mem[area] == expected, (start, step, height)
                cases += 1
    return cases


if __name__ == "__main__":
    out = Path(sys.argv[1])
    variants = ("views", "frames", "gcc30")
    run(out, variants)
    extra(out, variants)
    checks = {
        f.__name__: f(Probe(out / "frames.168.1.json.elf"))
        for f in (opaque, tall_posts)
    }
    print(checks)
    (out / "cache.json").write_text(json.dumps(checks, indent=2) + "\n")
