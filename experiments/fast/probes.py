"""Linked private-path checks against the previous IR960 image."""

from itertools import product
import struct

from experiments.median.probes import AREA, BASE, LIGHT, setup
from experiments.fast.flats import LIMIT, PAGES, THRESHOLD


def bins(p):
    # Check that clipping callbacks see no duplicates and retain reverse
    # order, even when segments cover multiple buckets or a list is full.
    seg = p.symbols["drawsegs"]
    p.word("viewheight", 168)
    p.word("vissprite_p", p.symbols["vissprites"] + 600)
    p.word("lastvisplane", p.symbols["visplanes"])
    p.word("lastopening", p.symbols["openings"])
    p.put(BASE + 36, 128)
    events = []
    p.hook("R_DrawVisSprite", lambda c: events.append(tuple(c.r[16:19])))
    p.hook("R_RenderMaskedSegRange", lambda c: events.append(tuple(c.r[16:19])))
    count = 0
    for n in (15, 16, 75, 256):
        intervals = []
        for i in range(n):
            x = i * 7 % 160 if n < 256 else 0
            y = min(159, x + 19) if n < 256 else 159
            masked = 0 if i % 7 == 0 and n < 256 else BASE + 1024
            p.put(seg + 48 * i, BASE + 512, x, y, 64, 64, 0, 0, 0, 0, 0, 0, masked)
            if masked:
                intervals.append((seg + 48 * i, x, y))
        p.word("ds_p", seg + 48 * n)
        p.call("R_DrawPlanes")
        assert bool(p.get("ir_bins_end")) == (n >= 16)
        for a, b in [
            (0, 0),
            (31, 31),
            (31, 32),
            (47, 50),
            (66, 95),
            (99, 111),
            (128, 159),
            (0, 159),
        ]:
            p.put(BASE + 8, a, b)
            events.clear()
            p.call("R_DrawSprite", BASE)
            assert events == [
                (ds, max(a, x), min(b, y))
                for ds, x, y in reversed(intervals)
                if a <= y and b >= x
            ] + [(BASE, a, b)]
            count += 1
    return count


def masked(images):
    for p in images:
        for k, v in dict(
            dc_x=49,
            dc_colormap=LIGHT + 768,
            centery=84,
            colfunc=p.symbols["R_DrawColumnLow"],
            spryscale=65536,
            sprtopscreen=0,
            mfloorclip=BASE + 5120,
            mceilingclip=BASE + 6144,
            ir_wallbase=LIGHT,
        ).items():
            p.word(k, v)
        p.mem[BASE : BASE + 2] = bytes([0, 168])
        p.mem[BASE + 172] = 255
    count = 0
    for step, mid, lo, hi in product(
        (4096, 11264, 11265, 65536, 0x800000),
        (-65536, 0, 131 << 16, 200 << 16),
        (0, 82),
        (83, 168),
    ):
        results = []
        for p in images:
            p.word("dc_texturemid", mid)
            p.word("dc_iscale", step)
            struct.pack_into("<h", p.mem, BASE + 5120 + 98, hi)
            struct.pack_into("<h", p.mem, BASE + 6144 + 98, lo - 1)
            p.mem[AREA] = bytes([97]) * 64032
            p.call("R_DrawMaskedColumn", BASE)
            results.append(
                (
                    p.mem[AREA],
                    *[
                        p.get(k)
                        for k in (
                            "dc_source",
                            "dc_yl",
                            "dc_yh",
                            "dc_texturemid",
                            "dc_postlength",
                        )
                    ],
                )
            )
        assert results[0] == results[1], (step, mid, lo, hi)
        count += 1
    return count


def pages(images):
    # Drive the actual copy, on-demand conversion, hit and overflow paths.
    for p in images:
        for k, v in dict(
            viewwidth=160,
            viewheight=168,
            viewx=-2020133,
            viewy=12345678,
            detailshift=1,
            spanfunc=p.symbols["R_DrawSpanLow"],
            ds_p=p.symbols["drawsegs"],
            lastopening=p.symbols["openings"],
            lastvisplane=p.symbols["visplanes"] + 664,
            skyflatnum=99,
            flattranslation=BASE + 5200,
            basexscale=-877,
            baseyscale=341,
        ).items():
            p.word(k, v)
        p.put(p.symbols["yslope"], *([73000] * 168))
        p.put(p.symbols["distscale"], *([65536] * 160))
        p.hook("W_CacheLumpNum", lambda c: c.r.__setitem__(16, BASE + (c.r[16] & 1)))
        p.hook("W_ReleaseLumpNum", lambda c: None)
    current = images[1]
    count = 0
    for flat in range(LIMIT + 1):
        for width, light in [
            (1, 0),
            (31, 0),
            (32, 1),
            (33, 2),
            (160, 3),
            (159, 3),
            (159, 4),
        ]:
            if flat < LIMIT and (
                width == 31
                or light in (1, 2, 3)
                and width != 159
                or flat == LIMIT - 1
                and light == 4
            ):
                current.put(
                    current.symbols["ir_shades"] + flat * 128 + light * 4, THRESHOLD - 1
                )
            for p in images:
                plane = p.symbols["visplanes"]
                p.put(BASE + 5200, flat)
                p.put(p.symbols["zlight"], *([LIGHT + light * 256] * 128))
                p.put(plane, 41 * 65536, 0, 0, 0, width - 1)
                p.mem[plane + 20 : plane + 664] = bytes(644)
                p.mem[plane + 21 : plane + 21 + width] = bytes([67]) * width
                p.mem[plane + 343 : plane + 343 + width] = bytes([68]) * width
                p.mem[AREA] = bytes([101]) * 64032
                p.call("R_DrawPlanes")
            assert images[0].mem[AREA] == current.mem[AREA], (flat, width, light)
            count += 1
    assert current.get("ir_flat_count") == LIMIT
    assert current.get("ir_shade_count") == PAGES
    return count


def solid(images):
    # Exercise the branch at width 3 and both signs of the tangent.
    for p in images:
        for name, value in dict(
            midtexture=1,
            segtextured=1,
            ir_wallbase=LIGHT,
            viewheight=168,
            centery=84,
            rw_offset=-129343,
            rw_distance=139002,
            walllights=BASE + 5120,
            rw_midtexturemid=25 * 65536,
            rw_scalestep=-79,
            topstep=187,
            bottomstep=-102,
        ).items():
            p.word(name, value)
        p.put(BASE + 5120, *[LIGHT + 256 * (i % 32) for i in range(48)])
        p.hook("R_GetColumn", lambda c: c.r.__setitem__(16, BASE + (c.r[17] & 127)))
    count = 0
    for width, angle in product((1, 2, 3, 7, 32), (0, 0x39000000, 0x45000000)):
        actual = []
        for p in images:
            p.word("rw_x", 0)
            p.word("rw_stopx", width)
            p.word("rw_centerangle", angle)
            p.word("rw_scale", 94000)
            p.word("topfrac", 4096)
            p.word("bottomfrac", 167 * 4096)
            p.mem[AREA] = bytes([79]) * 64032
            for key, clip in (("ceilingclip", -1), ("floorclip", 168)):
                struct.pack_into("<160h", p.mem, p.symbols[key], *([clip] * 160))
            p.call("R_RenderSegLoop")
            actual.append(
                (
                    p.mem[AREA],
                    *[
                        p.get(k)
                        for k in (
                            "rw_x",
                            "rw_scale",
                            "topfrac",
                            "bottomfrac",
                            "dc_iscale",
                            "dc_source",
                            "dc_texturemid",
                            "dc_colormap",
                        )
                    ],
                )
            )
        assert actual[0] == actual[1], (width, angle)
        count += 1
    return count


def check(previous, current):
    return dict(
        solid=solid([setup(previous), setup(current)]),
        sprite_bins=bins(setup(current)),
        masked_posts=masked([setup(previous), setup(current)]),
        flat_pages=pages([setup(previous), setup(current)]),
    )
