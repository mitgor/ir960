"""Differential checks for strip lengths, empty ray tags and clip copies."""

import json
from itertools import product
from pathlib import Path
import struct
import sys
from experiments.median.probes import AREA, BASE, LIGHT, setup


def floors(images, sparse=False):
    for p in images:
        a = p.symbols
        for k, v in dict(
            viewwidth=160,
            viewheight=168,
            viewx=-234567,
            viewy=1000000,
            detailshift=1,
            spanfunc=a["R_DrawSpanLow"],
            ds_p=a["drawsegs"],
            lastopening=a["openings"],
            lastvisplane=a["visplanes"] + 664,
            skyflatnum=99,
            flattranslation=BASE + 5120,
            basexscale=-378,
            baseyscale=611,
            ir_flat_palette=LIGHT,
            ir_flat_count=1,
        ).items():
            p.word(k, v)
        p.put(BASE + 5120, 0)
        p.put(a["ir_flat_slot"], 1)
        p.put(a["yslope"], *[500000 + 211 * y for y in range(168)])
        p.put(a["distscale"], *[65536 + 139 * x for x in range(160)])
        p.put(a["xtoviewangle"], *[13107200 * (80 - x) for x in range(160)])
        p.put(a["zlight"], *([LIGHT] * 128))
        if sparse:
            start = a["ir_sparse"]
            p.mem[start : start + 4096] = p.mem[BASE : BASE + 4096]
        p.put(a["ir_shades"], a["ir_shaded"])
        # A nonuniform first page, with unique colors at row boundaries.
        for y in range(64):
            start = a["ir_shaded"] + 2048 * y
            p.mem[start : start + 128] = bytes(
                (k * 47 + 53 * y) % 256 for k in range(128)
            )
    for width in range(1, 161):
        states = []
        for p in images:
            a = p.symbols
            plane = a["visplanes"]
            p.word("viewangle", (0, 0xFFFFFFFF, 0, 133700003)[width % 4])
            left = (160 - width) // 2
            p.put(plane, 65536 * 32, 0, 0, left, left + width - 1)
            p.mem[plane + 20 : plane + 664] = bytes([71]) * 322 + bytes([74]) * 322
            p.mem[AREA] = bytes([83]) * 64032
            if sparse:
                # Keep the heat counter below the threshold for conversion.
                p.put(a["ir_shades"], 0)
            p.call("R_DrawPlanes")
            if sparse:
                assert p.get("ir_shades") == 4 * width, (width, p.get("ir_shades"))
            assert p.mem[AREA] != bytes([83]) * 64032
            states.append(p.mem[AREA])
        assert states[0] == states[1], width
        candidate = images[1]
        tag = candidate.get("empty_tag")
        assert tag != candidate.get("viewangle")
        for i in range(160):
            addr = candidate.symbols["ir_rays"] + 16 * i
            angle, distance = struct.unpack_from("<II", candidate.mem, addr)
            assert distance or angle == tag
    return width


def clips(images):
    line, side, ld, sector, tex, v1, v2 = range(BASE, BASE + 896, 128)
    for p in images:
        p.put(line, v1, v2, 0, 0, side, ld)
        p.put(side, 0, 11)
        p.put(sector, -65536, 2 * 65536)
        p.put(v2, 65536, 65536)
        p.put(tex, 1)
        for k, v in dict(
            curline=line,
            frontsector=sector,
            backsector=0,
            texturetranslation=tex,
            viewwidth=320,
            viewz=0,
            fixedcolormap=1,
        ).items():
            p.word(k, v)
        p.hook("R_PointToDist", lambda c: c.r.__setitem__(16, 65536))
        p.hook("next_scale", lambda c: c.r.__setitem__(16, 32768))
        p.hook("R_CheckPlane", lambda c: None)
        for k, sign in (("ceilingclip", -1), ("floorclip", 1)):
            addr = p.symbols[k]
            p.mem[addr : addr + 640] = struct.pack(
                "<320h", *(sign * (i + 3) for i in range(320))
            )

        def render(c, p=p):
            p.put(p.symbols["drawsegs"] + 24, flags, 7, 9, keep & 1, keep & 2)
            p.word("maskedtexture", mask)

        p.hook("R_RenderSegLoop", render)
    count = 0
    for flags, keep, mask, (lo, hi) in product(
        range(4), range(4), (0, 1), [(0, 0), (7, 32), (0, 319), (319, 319)]
    ):
        states = []
        for p in images:
            seg = p.symbols["drawsegs"]
            addr = BASE + 2048
            p.word("ds_p", seg)
            p.word("lastopening", addr)
            p.mem[addr - 4 : addr + 1284] = bytes([161]) * 1288
            p.call("R_StoreWallRange", lo, hi)
            states.append(
                (
                    p.mem[seg : seg + 48],
                    p.get("lastopening"),
                    p.mem[addr - 4 : addr + 1284],
                )
            )
        assert states[0] == states[1], (flags, keep, mask, lo, hi)
        count += 1
    return count


if __name__ == "__main__":
    root = Path(sys.argv[1])
    paths = [root / (key + ".640.1.json.elf") for key in ("compact", "next")]
    checks = {fn.__name__: fn([setup(p) for p in paths]) for fn in (floors, clips)}
    if "--sparse" in sys.argv[2:]:
        checks["sparse"] = floors([setup(p) for p in paths], sparse=True)
    print(checks)
    (root / "boundaries.json").write_text(json.dumps(checks, indent=2) + "\n")
