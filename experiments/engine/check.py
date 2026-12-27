"""Check both compilers against independent scalar and byte-level references."""

import json
import random
import struct
import sys
from collections import Counter
from pathlib import Path

from bench import DST, LIGHT, MASK, SRC, Image, blank, light, source

out = Path(sys.argv[1])
images = [Image(tool, out) for tool in (sys.argv[2:] or ("gcc", "ir"))]
tests = Counter()
steps = {im.tool: Counter() for im in images}
rng = random.Random(960)
param = 0x260000


def signed(x):
    return ((x + 2**31) & MASK) - 2**31


def word():
    return signed(rng.getrandbits(32))


def check(name, args, answer=None, output=blank, record=b"", expected_record=None):
    tests[name] += 1
    for im in images:
        cpu = im.cpu
        cpu.mem[param - 16 : param + len(record) + 16] = (
            b"\x7e" * 16 + record + b"\x7e" * 16
        )
        steps[im.tool][name] += im.execute(
            name,
            [x & MASK for x in args],
            None if answer is None else answer & MASK,
            output,
        )
        expected = record if expected_record is None else expected_record
        assert (
            cpu.mem[param - 16 : param + len(expected) + 16]
            == b"\x7e" * 16 + expected + b"\x7e" * 16
        ), (name, im.tool, args)
        assert not cpu.frames and cpu.r[1] == 0x300000


edge = [-(2**31), -(2**31) + 1, -65537, -65536, -1, 0, 1, 65535, 65536, 2**31 - 1]
for a, b in [(a, b) for a in edge for b in edge] + [
    (word(), word()) for _ in range(4096)
]:
    check("FixedMul", [a, b], (a * b) >> 16)
for i in range(1536):
    x, y, a, b = [rng.randrange(-(1 << 27), 1 << 27) for _ in range(4)]
    dx, dy = word(), word()
    if i % 4 == 0:
        dx = 0
    if i % 4 == 1:
        dy = 0
    if i % 7 == 0:
        x, y = a, b
    if not dx:
        side = dy > 0 if x <= a else dy < 0
    elif not dy:
        side = dx < 0 if y <= b else dx > 0
    elif (dy ^ dx ^ (x - a) ^ (y - b)) < 0:
        side = (dy ^ (x - a)) < 0
    else:
        side = signed(((y - b) * (dx >> 16)) >> 16) >= signed(
            ((dy >> 16) * (x - a)) >> 16
        )
    check(
        "R_PointOnSide",
        [x, y, param],
        int(side),
        record=struct.pack("<4i", a, b, dx, dy),
    )
    check("P_AproxDistance", [x, y], abs(x) + abs(y) - (min(abs(x), abs(y)) >> 1))

box = [-(2**31), 2**31 - 1, 2**31 - 1, -(2**31)]
check("M_ClearBox", [param], record=bytes(16), expected_record=struct.pack("<4i", *box))
for i in range(256):
    x, y = word(), word()
    before = struct.pack("<4i", *box)
    if x < box[2]:
        box[2] = x
    elif x > box[3]:
        box[3] = x
    if y < box[1]:
        box[1] = y
    elif y > box[0]:
        box[0] = y
    check(
        "M_AddToBox",
        [param, x, y],
        record=before,
        expected_record=struct.pack("<4i", *box),
    )
    if i % 8 == 7:
        box = [100, -100, -10, 10]

for low in (0, 1):
    for n in range(321):
        for off in range(8):
            pos, step = rng.getrandbits(32), rng.getrandbits(32)
            expected = bytearray(blank)
            for i in range(n):
                p = (pos + i * step) & MASK
                v = light[source[(p >> 26) | ((p >> 4) & 4032)]]
                at = 16 + off + i * (1 + low)
                expected[at] = v
                if low:
                    expected[at + 1] = v
            check(
                "doom_span", [DST + off, SRC, LIGHT, pos, step, n, low], output=expected
            )
for n in (0, 1, 2, 3, 7, 8, 17, 199, 200):
    for post in (-1, 0, 1, 7, 128):
        for dst2 in (0, DST + 1, DST + 7):
            frac, step = rng.getrandbits(32), rng.getrandbits(32)
            expected = bytearray(blank)
            for i in range(n):
                k = signed(frac + i * step) >> 16
                k = k & 127 if post <= 0 else min(max(0, k), post - 1)
                v = light[source[k]]
                expected[16 + 320 * i] = v
                if dst2:
                    expected[16 + 320 * i + dst2 - DST] = v
            record = struct.pack("<7Ii", DST, dst2, SRC, LIGHT, frac, step, n, post)
            check("doom_column_c", [param], output=expected, record=record)
for off in range(8):
    for start in range(8):
        expected = bytearray(blank)
        expected[16 + off : 16 + off + 64000] = source[start : start + 64000]
        check("doom_screen_copy", [DST + off, SRC + start], output=expected)
    for n in [*range(33), 127, 128, 255, 4096, 64000]:
        v = word()
        expected = bytearray(blank)
        expected[16 + off : 16 + off + n] = bytes([v & 255]) * n
        check("doom_nl_memset", [DST + off, v, n], DST + off, expected)
        expected[16 + off : 16 + off + n] = source[7 - off : 7 - off + n]
        check("doom_nl_memcpy", [DST + off, SRC + 7 - off, n], DST + off, expected)
print(dict(tests), sum(tests.values()))
(out / "direct.json").write_text(
    json.dumps({"cases_per_compiler": tests, "instructions": steps}, indent=2) + "\n"
)
