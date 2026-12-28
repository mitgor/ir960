"""Linked tests for alignment dispatch, stationary actors and span tails."""

from itertools import product
from experiments.next.direct import BASE, Probe
from experiments.median.probes import AREA, SCREEN, setup


def actors(path):
    p = Probe(path)
    cap = p.symbols["thinkercap"]
    state = BASE + 512
    p.put(state + 16, 37)
    events = []
    p.hook("P_XYMovement", lambda c: events.append("xy"))
    p.hook("P_ZMovement", lambda c: events.append("z"))

    def transition(c):
        assert c.r[17] == 37
        events.append("state")
        c.r[16] = 1

    p.hook("P_SetMobjState", transition)
    p.word("respawnmonsters", 0)
    count = 0
    for offset, move, tics in product(
        range(0, 16, 4),
        ("x", "y", "z", "float", "rest", "skull", "kill"),
        (-1, 0, 1, 2, 127),
    ):
        obj = BASE + offset
        p.put(cap, obj, obj)
        p.put(obj, cap, cap, p.symbols["P_MobjThinker"])
        p.put(obj + 20, 7)
        p.put(obj + 56, 8 if move == "float" else 7)
        p.put(obj + 72, int(move == "x"), int(move == "y"), int(move == "z"))
        p.put(obj + 96, tics, state, {"skull": 1 << 24, "kill": 1 << 22}.get(move, 0))
        events.clear()
        p.call("P_RunThinkers")
        expected = []
        if move in ("x", "y", "skull"):
            expected.append("xy")
        if move in ("z", "float"):
            expected.append("z")
        if tics == 1:
            expected.append("state")
        assert events == expected, (offset, move, tics, events)
        assert p.cpu.rd32(obj + 96) == ((-1 if tics == -1 else tics - 1) & 0xFFFFFFFF)
        count += 1
    return count


def fills(path):
    p = Probe(path)
    count = 0
    for offset, byte, size in product(
        range(16), (0, 255, 0x391), (16, 319, 320, 321, 800)
    ):
        p.mem[BASE : BASE + 864] = bytes([47]) * 864
        addr = BASE + 16 + offset
        assert p.result("doom_nl_memset", addr, byte, size) == addr
        assert p.mem[BASE : BASE + 864] == bytes([47]) * (16 + offset) + bytes(
            [byte & 255]
        ) * size + bytes([47]) * (848 - offset - size)
        count += 1
    return count


def flat_edges(old, new):
    images = [setup(old), setup(new)]
    for p in images:
        for name, value in dict(
            viewwidth=160,
            viewheight=168,
            viewx=-234567,
            viewy=987654,
            detailshift=1,
            spanfunc=p.symbols["R_DrawSpanLow"],
            ds_p=p.symbols["drawsegs"],
            lastopening=p.symbols["openings"],
            lastvisplane=p.symbols["visplanes"] + 664,
            skyflatnum=99,
            flattranslation=BASE + 5200,
            basexscale=0,
            baseyscale=-669,
        ).items():
            p.word(name, value)
        p.put(BASE + 5200, 0)
        p.put(p.symbols["yslope"], *([73000] * 168))
        p.put(p.symbols["distscale"], *([65536] * 160))
        p.put(p.symbols["zlight"], *([p.get("colormaps")] * 128))
        p.hook("W_CacheLumpNum", lambda c: c.r.__setitem__(16, BASE))
        p.hook("W_ReleaseLumpNum", lambda c: None)
        p.put(p.symbols["ir_shades"], 8191)
    count = 0
    for width, x in product(range(1, 161), (0, 1023 * 64)):
        for p in images:
            plane = p.symbols["visplanes"]
            p.word("viewx", x)
            p.put(plane, 41 * 65536, 0, 0, 160 - width, 159)
            p.mem[plane + 20 : plane + 664] = bytes(644)
            p.mem[plane + 181 - width : plane + 181] = bytes([67]) * width
            p.mem[plane + 503 - width : plane + 503] = bytes([68]) * width
            p.mem[AREA] = bytes([111]) * 64032
            p.call("R_DrawPlanes")
            assert p.get("ir_shade_count") == 1
            assert p.mem[SCREEN + 68 * 320 + 318] != 111
        assert images[0].mem[AREA] == images[1].mem[AREA], (width, x)
        count += 1
    return count


def check(old, new):
    return dict(
        stationary_actors=actors(new),
        aligned_fills=fills(new),
        span_ends=flat_edges(old, new),
    )
