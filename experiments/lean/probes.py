"""Drive the linked wall cache through resolution, conversion and eviction."""

from experiments.lean.wall import HOT, LIT, TEXELS
from experiments.median.probes import AREA, BASE, LIGHT, SCREEN, setup


def walls(path, lit_limit=LIT, column_limit=TEXELS, texture=1, full_light=31):
    p = setup(path)
    p.word("ir_wall_live", LIGHT)
    p.word("centery", 84)
    p.word("numlumps", 2)
    for index, name in enumerate(
        (
            "texturewidthmask",
            "texturecolumnlump",
            "texturecolumnofs",
            "texturecomposite",
            "texturecompositesize",
            "lumpinfo",
        )
    ):
        p.word(name, BASE + 4096 + 128 * index)
    p.put(p.get("texturewidthmask") + 4, 3)
    p.put(p.get("texturecolumnlump") + 4, BASE + 5000)
    p.put(p.get("texturecolumnofs") + 4, BASE + 5024)
    p.put(BASE + 5000, 1, 1 | (1 << 16))
    p.put(BASE + 5024, 3 | (128 << 16), 387 | (131 << 16))
    info = p.get("lumpinfo") + 28
    data = BASE + 512
    owner = info + 20
    p.put(info + 8, BASE + 5040, 0, 512, data)
    p.put(data - 20, owner, 1, 0x1D4A11)
    p.put(p.get("texturecomposite") + 4, BASE + 1536)
    p.put(p.get("texturecompositesize") + 4, 512)
    # Move the synthetic texture to a profiled ID when testing admission hints.
    for key in (
        "texturewidthmask",
        "texturecolumnlump",
        "texturecolumnofs",
        "texturecomposite",
        "texturecompositesize",
    ):
        p.word(key, p.get(key) - 4 * (texture - 1))
    count = 0

    def draw(column, step, light, offset, first=0, last=167):
        nonlocal count
        mid = -12299
        p.mem[AREA] = bytes([181]) * 64032
        want = p.mem[AREA]
        for y in range(first, last + 1):
            index = ((mid + (y - 84) * step) >> 16) & 127
            color = p.mem[LIGHT + light * 256 + p.mem[BASE + offset + index]]
            pos = 16 + y * 320 + 94
            want[pos : pos + 2] = bytes([color, color])
        p.result(
            "ir_tier", texture, column, 47, first, last, mid, LIGHT + 256 * light, step
        )
        assert p.mem[AREA] == want, (column, step, light)
        count += 1

    assert SCREEN == AREA.start + 16
    for _ in range(2 + HOT // 168):
        for col, ofs in [(0, 515), (1, 1664), (2, 899)]:
            draw(col + 4, 79997, 21, ofs)
    # The third column is too close to the lump end to read 128 bytes.
    assert p.get("ir_lit_count") == 2
    for step in (0, 11264, 11265, 65536, 0x1FFFFF):
        for first, last in [(0, 0), (10, 9), (0, 15), (49, 65), (0, 167)]:
            draw(0, step, 21, 515, first, last)
            draw(1, step, 0, 1664, first, last)
    # A purged lump can reload at a new address with identical source bytes.
    new = BASE + 2304
    p.mem[new : new + 512] = p.mem[data : data + 512]
    p.put(new - 20, owner, 1, 0x1D4A11)
    p.put(owner, 0)
    events = []

    def reload(c):
        events.append(c.r[16])
        p.put(owner, new)
        c.r[16] = new

    p.hook("W_CacheLumpNum", reload)
    draw(0, 73453, 21, 2307)
    draw(0, 73453, 21, 2307)
    assert events == [1] and p.cpu.rd32(new - 16) == 8
    p.word("ir_lit_count", lit_limit)
    for _ in range(2 + HOT // 168):
        draw(3, 79997, full_light, 2435)
    assert p.get("ir_lit_count") == lit_limit
    p.put(p.symbols["ir_tex"] + 8 * texture, 0, 0)
    p.word("ir_tex_count", column_limit)
    draw(1, 73333, 7, 1664)
    assert p.get("ir_tex_count") == column_limit
    return count


def tiers(previous, current):
    """Compare visible segment state, clip arrays and screen including guards."""
    import struct
    from itertools import product

    images = [setup(previous), setup(current)]
    images[1].word("ir_wall_live", LIGHT)
    for p in images:
        for key, value in dict(
            segtextured=1,
            ir_wallbase=LIGHT,
            viewheight=168,
            centery=84,
            rw_offset=-129343,
            rw_distance=139002,
            walllights=BASE + 5120,
            rw_midtexturemid=25 * 65536,
            rw_toptexturemid=-93454,
            rw_bottomtexturemid=432145,
            rw_scalestep=-79,
            topstep=187,
            bottomstep=-102,
            pixhighstep=137,
            pixlowstep=-225,
            texturewidthmask=BASE + 5400,
            texturecolumnlump=BASE + 5500,
            texturecolumnofs=BASE + 5600,
            texturecomposite=BASE + 5700,
            texturecompositesize=BASE + 5800,
            maskedtexturecol=BASE + 6000,
        ).items():
            p.word(key, value)
        p.put(BASE + 5120, *[LIGHT + 256 * (i % 32) for i in range(48)])
        p.put(BASE + 5404, 3)
        p.put(BASE + 5504, BASE + 5900)
        p.put(BASE + 5604, BASE + 5912)
        p.put(BASE + 5704, BASE)
        p.put(BASE + 5804, 4096)
        p.put(BASE + 5912, 128 << 16, 256 | (384 << 16))
    total = 0
    for width, angle, mode in product(
        (1, 2, 7, 32), (0, 0x39000000, 0x45000000), (1, 2, 4, 6, 8, 14)
    ):
        rows = []
        for p in images:
            for k, v in dict(
                rw_x=0,
                rw_stopx=width,
                rw_centerangle=angle,
                rw_scale=94000,
                topfrac=4096,
                bottomfrac=167 * 4096,
                pixhigh=35 * 4096,
                pixlow=95 * 4096,
                midtexture=mode & 1,
                toptexture=(mode >> 1) & 1,
                bottomtexture=(mode >> 2) & 1,
                maskedtexture=(mode >> 3) & 1,
            ).items():
                p.word(k, v)
            p.mem[AREA] = bytes([79]) * 64032
            p.mem[BASE + 6000 : BASE + 6320] = bytes([0xA5]) * 320
            for key, clip in (("ceilingclip", -1), ("floorclip", 168)):
                struct.pack_into("<160h", p.mem, p.symbols[key], *([clip] * 160))
            p.call("R_RenderSegLoop")
            rows.append(
                (
                    p.mem[AREA],
                    p.mem[BASE + 6000 : BASE + 6320],
                    *(
                        p.get(k)
                        for k in (
                            "rw_x",
                            "rw_scale",
                            "topfrac",
                            "bottomfrac",
                            "pixhigh",
                            "pixlow",
                        )
                    ),
                    *(
                        p.mem[p.symbols[k] : p.symbols[k] + 320]
                        for k in ("ceilingclip", "floorclip")
                    ),
                )
            )
        assert rows[0] == rows[1], (width, angle, mode)
        total += 1
    return total
