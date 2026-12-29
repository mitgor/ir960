"""Small independent checks on the linked code, without modifying on-disk images."""

import itertools
import json
import random
import struct
import sys
from pathlib import Path

from experiments.three.direct import BASE, MASK, Image


class Probe(Image):
    def put(self, addr, *words):
        struct.pack_into(
            "<" + "I" * len(words), self.mem, addr, *(x & MASK for x in words)
        )

    def get(self, name):
        return self.cpu.rd32(self.symbols[name])

    def hook(self, name, fn):
        # Replace a dependency only in the private direct-test memory copy.
        # The timed engine executes the actual linked routines.
        address = self.cpu.hook_base + 4 * len(self.cpu.hooks)
        self.cpu.hooks[address] = fn
        if name:
            self.put(self.symbols[name], 0x84003000, address)
        return address

    def result(self, name, *args):
        self.call(name, *(x & MASK for x in args))
        return self.cpu.r[16]


def slope(num, den):
    return 2048 if den < 512 else min(2048, ((num << 3) & MASK) // (den >> 8))


def slopes(p):
    edge = [0, 1, 255, 256, 511, 512, 513, 1024, 1 << 29, 1 << 31, MASK]
    rng = random.Random(960)
    pairs = list(itertools.product(edge, repeat=2)) + [
        (rng.getrandbits(32), rng.getrandbits(32)) for _ in range(512)
    ]
    for x, y in pairs:
        assert p.result("SlopeDiv", x, y) == slope(x, y), (x, y)
    return len(pairs)


def angles(p):
    p.word("viewx", 2345)
    p.word("viewy", -9876)
    quarter = 1 << 30
    coords = [0, 1, 511, 512, 513, 1301, 65536, 0x1000000]
    coords += [-x for x in coords if x]
    for x, y in itertools.product(coords, repeat=2):
        sx, sy = abs(x), abs(y)
        t = slope(min(sx, sy), max(sx, sy))
        angle = p.cpu.rd32(p.symbols["tantoangle"] + 4 * t)
        if sx <= sy:
            angle = quarter - 1 - angle
        # Reflect the first octant. Doom subtracts one unit at the
        # horizontal/vertical boundary in alternating octants.
        if x < 0 and y < 0:
            angle += 2 * quarter
        elif x < 0:
            angle = 2 * quarter - 1 - angle
        elif y < 0:
            angle = -angle if sx > sy else -angle - 1
        if not (x or y):
            angle = 0
        assert p.result("R_PointToAngle", x + 2345, y - 9876) == angle & MASK, (
            x,
            y,
            angle,
            p.cpu.r[16],
        )
    return len(coords) ** 2


def tags(p):
    events = []
    p.hook("I_Error", lambda cpu: events.append(tuple(cpu.r[17:19])))
    cases = list(itertools.product((0, 1919505), (0, BASE + 64), (1, 6, 7, 8)))
    for ident, owner, tag in cases:
        events.clear()
        p.put(BASE - 20, owner, 0, ident)
        p.call("Z_ChangeTag2", BASE, tag, BASE + 128, 42)
        assert events == [(BASE + 128, 42)] * ((ident == 0) + (tag >= 7 and not owner))
        assert p.cpu.rd32(BASE - 16) == tag
    return len(cases)


def lumps(p):
    info, wad, cache, source = BASE, BASE + 256, BASE + 512, BASE + 1024
    p.word("numlumps", 2)
    p.word("lumpinfo", info)
    trace = []

    def length(cpu):
        assert cpu.r[16] == 1
        trace.append("length")
        cpu.r[16] = 42

    def allocate(cpu):
        assert cpu.r[16:19] == [42, 8, info + 48]
        trace.append("allocate")
        cpu.r[16] = cache

    def read(cpu):
        assert cpu.r[16:18] == [1, cache]
        trace.append("read")

    p.hook("W_LumpLength", length)
    p.hook("Z_Malloc", allocate)
    p.hook("W_ReadLump", read)
    for mapped, hit in itertools.product((0, source), (0, cache)):
        p.put(info + 36, wad, 77, 42, hit)
        p.put(wad + 4, mapped)
        p.put(cache - 20, info + 48, 0, 1919505)
        trace.clear()
        assert p.result("W_CacheLumpNum", 1, 8) == (source + 77 if mapped else cache)
        assert trace == ([] if mapped or hit else ["length", "allocate", "read"])
        assert p.cpu.rd32(cache - 16) == (8 if hit and not mapped else 0)
    return 4


def columns(p):
    mask, lumps, offs, composite = range(BASE, BASE + 256, 64)
    for name, value in (
        ("texturewidthmask", mask),
        ("texturecolumnlump", lumps),
        ("texturecolumnofs", offs),
        ("texturecomposite", composite),
    ):
        p.word(name, value)
    p.put(mask + 4, 3)
    p.put(lumps + 4, lumps + 16)
    p.put(offs + 4, offs + 16)
    struct.pack_into("<4h", p.mem, lumps + 16, 3, 0, -1, 50)
    struct.pack_into("<4H", p.mem, offs + 16, 0, 5, 32768, 65535)

    def generate(c):
        assert c.r[16] == 1
        p.put(composite + 4, BASE + 512)

    def fetch(c):
        assert c.r[16] in (3, 50) and c.r[17] == 8
        c.r[16] = BASE + 1024

    p.hook("R_GenerateComposite", generate)
    p.hook("W_CacheLumpNum", fetch)
    for i in range(-8, 8):
        if i % 4 == 1:
            p.put(composite + 4, 0)
        expected = (1024, 517, 512 + 32768, 1024 + 65535)[i % 4]
        assert p.result("R_GetColumn", 1, i) == BASE + expected, i
    return 16


def thinkers(p):
    cap = p.symbols["thinkercap"]
    log = []
    p.hook("Z_Free", lambda c: log.append(("free", c.r[16])))
    action = p.hook(None, lambda c: log.append(("run", c.r[16])))
    cases = 0
    for actions in itertools.product((0, action, MASK), repeat=3):
        nodes = [cap, BASE, BASE + 32, BASE + 64, cap]
        p.put(cap, nodes[-2], nodes[1])
        for i, func in enumerate(actions, 1):
            p.put(nodes[i], nodes[i - 1], nodes[i + 1], func)
        log.clear()
        p.call("P_RunThinkers")
        assert log == [
            ("free" if f == MASK else "run", addr)
            for f, addr in zip(actions, nodes[1:])
            if f
        ]
        remaining = (
            [cap] + [addr for f, addr in zip(actions, nodes[1:]) if f != MASK] + [cap]
        )
        for a, b in zip(remaining, remaining[1:]):
            assert p.cpu.rd32(a + 4) == b and p.cpu.rd32(b) == a
        cases += 1
    return cases


def objects(p):
    events = []
    state = BASE + 512
    p.put(state + 16, 37)

    def movement(cpu, kind):
        events.append(kind)
        if remove:
            p.put(BASE + 8, MASK)

    def transition(c):
        assert c.r[16:18] == [BASE, 37]
        events.append("state")
        c.r[16] = 1

    p.hook("P_XYMovement", lambda c: movement(c, "xy"))
    p.hook("P_ZMovement", lambda c: movement(c, "z"))
    p.hook("P_SetMobjState", transition)
    p.hook("P_Random", lambda c: c.r.__setitem__(16, random_value))
    p.hook("P_NightmareRespawn", lambda c: events.append("respawn"))
    p.word("respawnmonsters", 1)
    p.word("leveltime", 32)
    cases = 0
    for xy, z, remove, tics, random_value in itertools.product(
        (0, 1), (0, 1), (0, 1), (-1, 1, 3), (4, 5)
    ):
        p.put(BASE + 8, 0)
        p.put(BASE + 72, xy, 0, z)
        p.put(BASE + 96, tics, state, 1 << 22)
        p.put(BASE + 116, 419)
        events.clear()
        p.call("P_MobjThinker", BASE)
        expected = (["xy"] if xy else []) + (["z"] if z and not (xy and remove) else [])
        if not (remove and (xy or z)):
            if tics == 1:
                expected.append("state")
            if tics == -1 and random_value <= 4:
                expected.append("respawn")
            if tics > 0:
                assert p.cpu.rd32(BASE + 96) == tics - 1
        assert events == expected, (events, expected)
        cases += 1
    return cases


def sprites(p):
    seg = p.symbols["drawsegs"]
    p.word("viewheight", 200)
    log = []
    p.hook("R_DrawVisSprite", lambda c: log.append(tuple(c.r[16:19])))
    floor, ceil = BASE + 512, BASE + 1536
    for i in range(320):
        struct.pack_into("<h", p.mem, floor + 2 * i, 160 - i % 40)
        struct.pack_into("<h", p.mem, ceil + 2 * i, i % 40)
    cases = 0
    for flag, (left, right) in itertools.product(
        range(4), [(0, 319), (0, 0), (145, 170), (319, 319)]
    ):
        p.put(BASE + 8, left, right, 0, 0, 0, 20)
        p.put(BASE + 36, 128)
        p.put(seg, 0, 0, 319, 256, 256, 0, flag, 10, 0, ceil, floor, 0)
        p.word("ds_p", seg + 48 if flag else seg)
        p.call("R_DrawSprite", BASE)
        assert log.pop() == (BASE, left, right)
        for k, addr in (("cliptop", "mceilingclip"), ("clipbot", "mfloorclip")):
            assert p.get(addr) == p.symbols[k]
        for x in range(left, right + 1):
            assert struct.unpack_from("<h", p.mem, p.get("mfloorclip") + 2 * x)[0] == (
                160 - x % 40 if flag & 1 else 200
            )
            assert struct.unpack_from("<h", p.mem, p.get("mceilingclip") + 2 * x)[
                0
            ] == (x % 40 if flag & 2 else -1)
        cases += 1
    return cases


def planes(p):
    plane = p.symbols["visplanes"]
    p.word("ds_p", p.symbols["drawsegs"])
    p.word("lastopening", p.symbols["openings"])
    p.word("lastvisplane", plane + 664)
    p.word("skyflatnum", 1)
    p.word("flattranslation", BASE)
    p.word("firstflat", 5)
    p.put(BASE, 10)
    calls = []

    def fetch(cpu):
        assert cpu.r[16:18] == [15, 1]
        cpu.r[16] = BASE + 512

    def column(cpu):
        cpu.r[16] = BASE + 256

    p.hook("W_CacheLumpNum", fetch)
    p.hook("R_GetColumn", column)
    p.hook("W_ReleaseLumpNum", lambda c: calls.append(c.r[16]))
    p.hook("R_MakeSpans", lambda c: calls.append(tuple(c.r[16:21])))
    p.word(
        "colfunc",
        p.hook(
            None,
            lambda c: calls.append((p.get("dc_x"), p.get("dc_yl"), p.get("dc_yh"))),
        ),
    )
    p.word("pspriteiscale", -123456)
    cases = 0
    for sky, shift, (lo, hi) in itertools.product(
        (0, 1), (0, 1), [(0, 0), (10, 22), (319, 319), (0, 319), (2, 1)]
    ):
        p.word("detailshift", shift)
        p.put(plane, -256, sky, 64, lo, hi)
        p.mem[plane + 20 : plane + 664] = bytes([5]) * 322 + bytes([99]) * 322
        calls.clear()
        p.call("R_DrawPlanes")
        if hi < lo:
            assert not calls
        elif sky:
            assert p.get("dc_iscale") == (-123456 >> shift) & MASK
            assert calls == [(x, 5, 99) for x in range(lo, hi + 1)]
        else:
            assert p.get("planeheight") == 256 and p.get("ds_source") == BASE + 512
            assert calls == [
                (x, 255 if x == lo else 5, 99, 255 if x > hi else 5, 99)
                for x in range(lo, hi + 2)
            ] + [15]
        cases += 1
    return cases


def walls(p):
    # A single-sided segment. Keep geometry, texture state and the real
    # FixedMul routine, intercept downstream plane and pixel dispatch.
    line, side, ld, sector, tex, v1, v2 = range(BASE, BASE + 896, 128)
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
    p.hook("R_ScaleFromGlobalAngle", lambda c: c.r.__setitem__(16, 32768))
    # The specialized wall caller supplies a relative angle directly.
    if "next_scale" in p.symbols:
        p.hook("next_scale", lambda c: c.r.__setitem__(16, 32768))
    checks = []
    p.hook("R_CheckPlane", lambda c: checks.append(tuple(c.r[17:19])))
    p.hook(
        "R_RenderSegLoop", lambda c: checks.append((p.get("rw_x"), p.get("rw_stopx")))
    )
    seg = p.symbols["drawsegs"]
    for lo, hi in ((0, 0), (0, 319), (12, 17), (319, 319)):
        checks.clear()
        p.word("ds_p", seg)
        p.call("R_StoreWallRange", lo, hi)
        assert checks == [(lo, hi), (lo, hi), (lo, hi + 1)], checks
        assert p.get("ds_p") == seg + 48
        assert struct.unpack_from("<5I", p.mem, seg) == (line, lo, hi, 32768, 32768)
        assert p.cpu.rd32(seg + 24) == 3
        assert p.get("rw_midtexturemid") == 2 * 65536 + 11
    p.word("ds_p", seg + 256 * 48)
    checks.clear()
    p.call("R_StoreWallRange", 0, 10)
    assert not checks and p.get("ds_p") == seg + 256 * 48
    return 5


tests = dict(
    R_StoreWallRange=walls,
    R_DrawSprite=sprites,
    P_MobjThinker=objects,
    R_DrawPlanes=planes,
    W_CacheLumpNum=lumps,
    Z_ChangeTag2=tags,
    R_PointToAngle=angles,
    R_GetColumn=columns,
    SlopeDiv=slopes,
    P_RunThinkers=thinkers,
)
if __name__ == "__main__":
    out = Path(sys.argv[1])
    counts = {}
    for v in ("gcc30", "matched", "ir30"):
        counts[v] = {
            k: test(Probe(out / f"{v}.2000.1.json.elf")) for k, test in tests.items()
        }
        print(v, counts[v])
    (out / "direct-next.json").write_text(json.dumps(counts, indent=2) + "\n")
