"""Independent references for the ABI, pressure, FIFO, unroll and RAM1 tests."""

import hashlib
import json
import random
import struct
import sys
from pathlib import Path

from bench import DST, LIGHT, MASK, SRC, TEXT, Image, blank, light, source
from i960fast import CPU

out = Path(sys.argv[1])


def abi():
    result = {}
    for variant in ["gcc", "ir"]:
        im = Image(variant, out)
        c = im.cpu
        stack = 0x300000

        def run(name, args, expected):
            sentinel = b"\xa5" * 1152
            c.mem[stack - 128 : stack + 1024] = sentinel
            c.r = [0] * 36
            c.r[1], c.r[31] = stack, stack - 64
            c.r[16 : 16 + len(args)] = args
            c.r[24:29] = range(100, 105)
            before = c.steps
            c.run(im.sym["_" + name], 50000)
            assert c.r[16] == expected & MASK, (name, args, c.r[16], expected)
            assert c.r[24:29] == list(range(100, 105)) and not c.frames
            assert (c.r[1], c.r[31]) == (stack, stack - 64)
            assert (
                c.mem[stack - 128 : stack] == sentinel[:128]
                and c.mem[stack + 768 : stack + 1024] == sentinel[:256]
            )
            return c.steps - before

        def slot(n):
            return 16 + ((n - 1) & 15) * 4

        def value(args):
            return (17 + sum((i + 1) * v for i, v in enumerate(args))) & MASK

        def aligned(cpu):
            assert cpu.r[31] % 64 == 0 and cpu.r[1] == cpu.r[31] + 64

        for n in range(9):
            c.watch[im.sym["_gcc" + str(n)]] = aligned
        nested_steps = 0
        rng = random.Random(960)
        for n in range(9):
            for i in range(32):
                args = [rng.getrandbits(32) for _ in range(n)]
                a, b = value(args), value(args[::-1])
                nested_steps += run("start" + str(n), args, ((b + slot(b)) ^ a) + a)
        assert c.maxdepth >= 3
        if variant == "ir":
            for n in range(1, 34):
                words = list(struct.unpack_from("<24I", source))
                expected = ((words[0] - words[1]) * (1 if n % 2 else -1)) + sum(
                    words[2:]
                )
                run("pressure", [SRC, n], expected)
                run("pressure_call", [SRC, n], expected ^ (17 + slot(17)))
        totals = {}
        for fn in ["inline_fifo", "call_fifo"]:
            totals[fn] = sum(
                run(fn, [v], slot(v)) for v in [*range(257), MASK - 1, MASK]
            )
        result[variant] = dict(
            nested=9 * 32,
            depth=c.maxdepth,
            pressure=66 if variant == "ir" else 0,
            nested_steps=nested_steps,
            fifo_cases=259,
            **totals,
        )
    return result


def fnv(data):
    h = 2166136261
    for v in data:
        h = ((h ^ v) * 16777619) & MASK
    return h


def sweep(directory):
    images = [Image(n, directory) for n in ["gcc", "hot", "ir960"]]
    cases = 0
    for offset in range(4):
        for n in [*range(19), 23, 24, 25, 31, 32, 33, 127, 128, 129, 199, 200]:
            data = source[offset : offset + n]
            copied = bytearray(blank)
            copied[19 - offset : 19 - offset + n] = data
            pixels = bytearray(blank)
            frac, step = 0xFFFFABCD, 0x80018001
            for i in range(n):
                pixels[16 + offset + 320 * i] = light[
                    source[((frac + step * i) >> 16) & 127]
                ]
            for img in images:
                img.execute(
                    "stage_frame",
                    [DST + 3 - offset, SRC + offset, n],
                    fnv(data),
                    copied,
                )
                img.execute(
                    "column", [DST + offset, SRC, LIGHT, frac, step, n], None, pixels
                )
            cases += 2
    for img in images:
        trace = []
        img.cpu.trace_memory = lambda op, a: (
            trace.append((op, a)) if SRC <= a < DST + 65536 else None
        )
        copied = bytearray(blank)
        copied[16:4112] = source[:4096]
        expected = [
            pair
            for i in range(0, 4096, 4)
            for pair in [(0x90, SRC + i), (0x92, DST + i)]
        ]
        for fn, args, h in [
            ("copy_page", [], None),
            ("checked_page", [2166136261], fnv(source[:4096])),
        ]:
            trace.clear()
            img.execute(fn, [DST, SRC, *args], h, copied)
            assert trace == expected, (img.tool, fn, trace[:8])
        img.cpu.trace_memory = None
    # Count executed instructions in the unrolled body and scalar tail, including
    # a non-zero remainder. Keep zero-length entry/exit measurements separate.
    im = images[-1]
    breakdown = {}
    for fn, n in [("stage_frame", 64767), ("column", 199)]:
        c = im.cpu
        c.cnt = [0] * len(c.cnt)
        args = [DST, SRC, n] if fn == "stage_frame" else [DST, SRC, LIGHT, 0, 0, n]
        output = bytearray(blank)
        if fn == "stage_frame":
            output[16 : 16 + n] = source[:n]
        else:
            for i in range(n):
                output[16 + i * 320] = light[source[0]]
        total = im.execute(
            fn, args, fnv(source[:n]) if fn == "stage_frame" else None, output
        )

        def block(i):
            a, b = [(im.sym[f"L{fn}_b{k}"] - TEXT) // 4 for k in (i, i + 1)]
            return sum(c.cnt[a:b])

        breakdown[fn] = dict(
            n=n, body=block(4), tail=block(6), other=total - block(4) - block(6)
        )
    return dict(
        boundary_cases=cases, volatile_operations_per_backend=4096, loops=breakdown
    )


def renderer():
    im = Image("doom", out)
    addr = 0x260000
    cases = 0
    for length in [-1, 0, 1, 16, 128]:
        for count in [0, 1, 2, 3, 7, 8, 17, 199, 200]:
            for dst2 in [0, DST + 1, DST + 5]:
                for frac, step in [(0xFFFF1000, 0x12345), (0x7FFFABCD, 0x80000001)]:
                    struct.pack_into(
                        "<8I",
                        im.cpu.mem,
                        addr,
                        DST,
                        dst2,
                        SRC,
                        LIGHT,
                        frac,
                        step,
                        count,
                        length & MASK,
                    )
                    pixels = bytearray(blank)
                    for i in range(count):
                        signed = ((frac + step * i + 0x80000000) & MASK) - 0x80000000
                        index = signed >> 16
                        index = (
                            min(max(index, 0), length - 1)
                            if length > 0
                            else index & 127
                        )
                        pixel = light[source[index]]
                        pixels[16 + 320 * i] = pixel
                        if dst2:
                            pixels[16 + dst2 - DST + 320 * i] = pixel
                    im.execute("doom_column_c", [addr], None, pixels)
                    cases += 1
    return cases


def ram1():
    base, eng, src, stage = 0xC0710000, 0xC0705300, 0xC0810000, 0xC07D1000

    class Code:
        def __getitem__(self, addr):
            assert base <= addr < base + 0x4000
            return binary[addr - base]

    results = {}
    for variant in ["original", "gcc", "ir"]:
        folder = out / "runner" / variant
        binary = (folder / "runner-page.bin").read_bytes()
        sym = {
            v[2]: int(v[0], 16)
            for v in map(
                str.split, (folder / "runner.symbols").read_text().splitlines()
            )
            if len(v) == 3
        }
        cpu = CPU(0x4000, base, 0x4000)
        cpu.mem = Code()
        cpu.hook_base = 1 << 32
        counts = {}
        for seq, stop in [(1, False), (2, False), (32, False), (33, True)]:
            words = {
                sym["_running"]: 1,
                sym["_frames"]: seq - 1,
                sym["_frame_fnv_interval"]: 32,
            }
            staged = bytearray(b"\xa5" * 131072)
            writes = []

            def read(addr):
                if src <= addr < src + 65536:
                    return struct.unpack_from("<I", source, addr - src)[0]
                return words.get(addr, 0)

            def write(addr, value):
                if stage <= addr < stage + len(staged):
                    offset = len(writes) * 4
                    assert addr == stage + (offset // 4096) * 8192 + offset % 4096
                    struct.pack_into("<I", staged, addr - stage, value)
                    writes.append(addr)
                    return
                words[addr] = value
                if addr == eng + 24:
                    assert (
                        value == seq
                        and words[eng + 12] == 3
                        and words[eng + 32] == stage
                    )
                    assert words[eng + 36] == (fnv(source) if seq in (1, 32) else 0)
                    assert len(writes) == 16384
                    for i in range(16):
                        assert (
                            staged[i * 8192 : i * 8192 + 4096]
                            == source[i * 4096 : i * 4096 + 4096]
                        )
                        assert (
                            staged[i * 8192 + 4096 : (i + 1) * 8192] == b"\xa5" * 4096
                        )
                    if stop:
                        words[eng + 20] = 0x504F5453
                    else:
                        words[eng + 28] = value

            cpu.mmio, cpu.mmio_write = read, write
            cpu.r = [0] * 36
            cpu.r[1] = 0xC06E0000
            cpu.r[16:20] = 100, src, 65536, seq
            before = cpu.steps
            cpu.run(sym["_mark"], 1000000)
            assert cpu.r[16] == (MASK if stop else 1) and words[eng + 24] == seq
            assert not words.get(eng + 48)
            counts[str(seq)] = cpu.steps - before
        results[variant] = dict(
            payload_bytes=(folder / "runner.bin").stat().st_size,
            bytes=len(binary),
            sha256=hashlib.sha256(binary).hexdigest(),
            steps=counts,
        )
    return results


if __name__ == "__main__":
    report = {
        "renderer_cases": renderer(),
        "abi": abi(),
        "ram1": ram1(),
        "variants": {},
    }
    for v in "248as":
        folder = out / ("v" + v)
        report["variants"][v] = {
            **json.loads((folder / "results.json").read_text()),
            **sweep(folder),
        }
    print(json.dumps(report, indent=2))
