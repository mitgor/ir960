"""Differential checks for the pinned private renderer paths."""

from itertools import product
from experiments.next.direct import BASE, Probe

LIGHT = BASE + 8192
SCREEN = BASE + 32768
AREA = slice(SCREEN - 16, SCREEN + 64016)


def setup(path):
    p = Probe(path)
    p.word("colormaps", LIGHT)
    p.word("ir_pair_base", LIGHT)
    colors = bytes((i * 37 + i // 256) & 255 for i in range(8192))
    p.mem[LIGHT : LIGHT + 8192] = colors
    p.put(p.symbols["columnofs"], *range(320))
    p.put(p.symbols["ylookup"], *(SCREEN + 320 * y for y in range(200)))
    pairs = p.symbols["ir_pair_maps"]
    p.mem[pairs : pairs + 16384] = bytes(x for x in colors for _ in range(2))
    p.mem[BASE : BASE + 4096] = bytes((i * 19 + i // 64) & 255 for i in range(4096))
    return p


def sweep(images):
    # Compare full output, guard bytes, row caches and span start indices.
    for p in images:
        plane = p.symbols["visplanes"]
        for k, v in dict(
            viewwidth=160,
            viewheight=168,
            viewx=-5123456,
            viewy=8912345,
            detailshift=1,
            spanfunc=p.symbols["R_DrawSpanLow"],
            ds_p=p.symbols["drawsegs"],
            lastopening=p.symbols["openings"],
            lastvisplane=plane + 664,
            skyflatnum=99,
            flattranslation=BASE + 5120,
            basexscale=-378,
            baseyscale=611,
        ).items():
            p.word(k, v)
        p.put(
            p.symbols["yslope"], *(21000000 // (abs(2 * y - 167)) for y in range(168))
        )
        p.put(p.symbols["distscale"], *(65536 + 139 * x for x in range(160)))
        p.put(p.symbols["xtoviewangle"], *(13107200 * (80 - x) for x in range(160)))
        p.put(p.symbols["zlight"], *(LIGHT + 256 * (i % 32) for i in range(128)))
        p.hook("W_CacheLumpNum", lambda c: c.r.__setitem__(16, BASE))
        p.hook("W_ReleaseLumpNum", lambda c: None)
    count = 0
    for height, angle, width, fixed in product(
        (0, 41, 131, -131), (0, 0x9FFFFFFF), (1, 32, 33, 160), (0, LIGHT + 768)
    ):
        values = []
        for p in images:
            plane = p.symbols["visplanes"]
            p.word("fixedcolormap", fixed)
            p.word("viewangle", angle)
            p.put(plane, height * 65536, 0, 0, 0, width - 1)
            p.mem[plane + 20 : plane + 664] = bytes(644)
            for x in range(width):
                p.mem[plane + 21 + x] = 255 if x % 17 == 9 else 79 + (x // 3) % 4
                p.mem[plane + 343 + x] = 88 - (x // 5) % 3
            p.mem[AREA] = bytes([171]) * 64032
            p.call("R_DrawPlanes")
            result = [p.mem[AREA]]
            for name in (
                "cachedheight",
                "cacheddistance",
                "cachedxstep",
                "cachedystep",
                "spanstart",
            ):
                a = p.symbols[name]
                result.append(p.mem[a : a + 168 * 4])
            values.append(result)
        assert values[0] == values[1], (height, angle, width, fixed)
        count += 1
    return count


def walls(images):
    count = 0
    for x, step, light, n in product(
        (0, 77, 159),
        (0, 11264, 11265, 65536, 173111),
        (LIGHT, LIGHT + 7936, LIGHT + 8192),
        (0, 1, 16, 167),
    ):
        for p in images:
            for k, v in dict(
                dc_yl=1,
                dc_yh=n,
                dc_x=x,
                dc_texturemid=-123456,
                dc_source=BASE,
                dc_colormap=light,
                centery=84,
                dc_iscale=step,
            ).items():
                p.word(k, v)
            p.mem[AREA] = bytes([83]) * 64032
        images[0].call("R_DrawColumnLow")
        images[1].call("ir_wallcolumn", BASE, LIGHT)
        assert images[0].mem[AREA] == images[1].mem[AREA], (x, step, light, n)
        count += 1
    return count


def textures(p):
    info, wad, cache = BASE + 1024, BASE + 1536, BASE + 2048
    for k, v in dict(
        texturewidthmask=BASE,
        texturecolumnlump=BASE + 16,
        texturecolumnofs=BASE + 32,
        lumpinfo=info,
        numlumps=2,
    ).items():
        p.word(k, v)
    p.put(BASE, 0)
    p.put(BASE + 16, BASE + 256)
    p.put(BASE + 32, BASE + 512)
    p.put(BASE + 256, 1)
    p.put(BASE + 512, 65535)
    calls = []

    def slow(c):
        calls.append(tuple(c.r[16:18]))
        c.r[16] = cache

    p.hook("W_CacheLumpNum", slow)
    count = 0
    for mapped, hit, owner, ident in product(
        (0, BASE), (0, cache), (0, info + 48), (0, 0x1D4A11)
    ):
        p.put(info + 36, wad, 77, 42, hit)
        p.put(wad + 4, mapped)
        p.put(cache - 20, owner, 1, ident)
        calls.clear()
        assert p.result("R_GetColumn", 0, -1) == 65535 + (
            mapped + 77 if mapped else cache
        )
        valid = not mapped and hit and owner and ident
        assert calls == ([] if mapped or valid else [(1, 8)])
        assert p.cpu.rd32(cache - 16) == (8 if valid else 1)
        count += 1
    return count


def check(previous, current):
    return dict(
        sweep=sweep([setup(previous), setup(current)]),
        walls=walls([setup(previous), setup(current)]),
        textures=textures(Probe(current)),
    )
