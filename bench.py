"""Execute three linked i960 ELF files under the same functional interpreter."""

import hashlib
import json
import random
import struct
import sys
from pathlib import Path

from i960fast import CPU

TEXT, SRC, DST, LIGHT = 0x100000, 0x200000, 0x220000, 0x240000
MASK = 0xFFFFFFFF
rng = random.Random(960)
source = bytes(rng.randrange(256) for _ in range(65536))
light = bytes(rng.randrange(256) for _ in range(256))
blank = b"\xa5" * 65568


class Image:
    def __init__(self, tool, root):
        self.tool = tool
        data = (root / (tool + ".elf")).read_bytes()
        self.sym = {
            q[2]: int(q[0], 16)
            for q in map(str.split, (root / (tool + ".sym")).read_text().splitlines())
            if len(q) == 3
        }
        cpu = self.cpu = CPU(4 << 20, TEXT, 0x10000)
        (start,) = struct.unpack_from("<I", data, 28)
        size, n = struct.unpack_from("<HH", data, 42)
        for i in range(n):
            t, off, va, _, length, _ = struct.unpack_from("<6I", data, start + size * i)
            if t == 1 and length:
                cpu.mem[va : va + length] = data[off : off + length]
        cpu.mem[SRC : SRC + len(source)] = source
        cpu.mem[LIGHT : LIGHT + 256] = light

    def execute(self, name, args, expected, output):
        c = self.cpu
        c.r = [0] * 36
        c.r[1], c.r[31] = 0x300000, 0x300000 - 64
        c.r[16 : 16 + len(args)] = args
        c.r[24:29] = [100 + i for i in range(5)]
        c.mem[DST - 16 : DST + 65552] = blank
        before = c.steps
        c.run(self.sym["_" + name], 2000000)
        if expected is not None and c.r[16] != expected:
            raise ValueError((self.tool, name, args, expected, c.r[16]))
        if (
            c.mem[DST - 16 : DST + 65552] != output
            or c.mem[SRC : SRC + 65536] != source
            or c.mem[LIGHT : LIGHT + 256] != light
            or c.r[24:29] != [100 + i for i in range(5)]
        ):
            raise ValueError((self.tool, name, args, "memory or preserved registers"))
        return c.steps - before


if __name__ == "__main__":
    root = Path(sys.argv[1])
    images = [Image(name, root) for name in ("gcc", "hot", "ir960")]
    rows = {}
    tests = 0

    def check(name, args, expected, output=blank, metric=None):
        global tests
        steps = [img.execute(name, args, expected, output) for img in images]
        tests += 1
        if metric:
            rec = rows.setdefault(metric, {"gcc": 0, "hot": 0, "ir960": 0, "calls": 0})
            rec["calls"] += 1
            for img, count in zip(images, steps):
                rec[img.tool] += count

    for n in [*range(18), 31, 127, 255, 4095, 4096, 64000, 64768, 65536]:
        h = 2166136261
        for v in source[:n]:
            h = ((h ^ v) * 16777619) & MASK
        check("frame_fnv", [SRC, n], h, metric="fnv_64768" if n == 64768 else None)
        copied = bytearray(blank)
        copied[16 : 16 + n] = source[:n]
        check(
            "stage_frame",
            [DST, SRC, n],
            h,
            copied,
            "stage_64768" if n == 64768 else None,
        )
    for n in [*range(18), 31, 127, 159, 199, 200]:
        frac, step = rng.getrandbits(32), rng.getrandbits(32)
        pixels = bytearray(blank)
        for i in range(n):
            pixels[16 + 320 * i] = light[source[((frac + step * i) >> 16) & 127]]
        check(
            "column",
            [DST, SRC, LIGHT, frac, step, n],
            None,
            pixels,
            "column_200" if n == 200 else None,
        )
    for mask in (
        [0] + [1 << i for i in range(32)] + [rng.getrandbits(32) for i in range(128)]
    ):
        check(
            "ready_index",
            [mask],
            (mask & -mask).bit_length() - 1 if mask else 32,
            metric="ready_mix",
        )
    for _ in range(256):
        head, tail = rng.getrandbits(32), rng.getrandbits(32)
        mask = (1 << rng.randrange(1, 33)) - 1
        check(
            "ring_space",
            [head, tail, mask],
            (tail - head - 1) & mask,
            metric="ring_mix",
        )
    for offset in range(0, 65536, 4096):
        page = source[offset : offset + 4096]
        copied = bytearray(blank)
        copied[16 : 16 + 4096] = page
        check("copy_page", [DST, SRC + offset], None, copied, "copy_16_pages")
        seed = rng.getrandbits(32)
        h = seed
        for v in page:
            h = ((h ^ v) * 16777619) & MASK
        check("checked_page", [DST, SRC + offset, seed], h, copied, "checked_16_pages")
        bit = (seed & -seed).bit_length() - 1 if seed else 32
        check("invoke", [DST, SRC + offset, seed], h ^ ((seed - bit - 1) & 255), copied)
    for row in rows.values():
        row["vs_hot_pct"] = round((row["ir960"] / row["hot"] - 1) * 100, 2)
        row["instruction_delta_pct"] = round((row["ir960"] / row["gcc"] - 1) * 100, 2)
    print(
        json.dumps(
            {
                "cases_per_backend": tests,
                "steps": rows,
                "linked_span": {i.tool: i.sym["_invoke"] - TEXT for i in images},
                "sha256": {
                    k: hashlib.sha256((root / k).read_bytes()).hexdigest()
                    for k in ("gcc.s", "hot.s", "ir960.s", "caller.s", "input.ir")
                },
            },
            indent=2,
        )
    )
