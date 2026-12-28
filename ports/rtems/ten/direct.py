"""Re-link the measured objects with fixed globals and observed external calls."""

from collections import Counter
import sys
from pathlib import Path
from bench import DST, Image, blank


class Fatal(Exception):
    pass


def probe(img, name, args, setup, writes):
    cpu = img.cpu
    calls = []

    def record(n, count):
        def hook(c):
            calls.append((n, *c.r[16 : 16 + count]))
            if n == 0:
                raise Fatal()

        return hook

    cpu.hooks = {0x400000 + 16 * i: record(i, k) for i, k in enumerate((3, 7, 1, 1, 1))}
    cpu.mem[DST - 16 : DST + 65552] = blank
    for ofs, value in writes:
        cpu.wr32(DST + ofs, value)

    def run(func, params):
        cpu.r = [0] * 36
        cpu.r[1], cpu.r[31] = 0x300000, 0x300000 - 64
        cpu.r[16 : 16 + len(params)] = params
        cpu.r[24:29] = [100 + i for i in range(5)]
        cpu.run(img.sym["_" + func], 100000)
        if cpu.r[24:29] != list(range(100, 105)) or cpu.r[30] or cpu.frames:
            raise ValueError(f"{name}: damaged ABI")

    for func, params in setup:
        run(func, params)
    try:
        run(name, args)
        result = (
            cpu.r[16]
            if name
            in (
                "_Heap_Initialize",
                "_Heap_Allocate",
                "_Thread_Start",
                "_Workspace_Allocate_or_fatal_error",
            )
            else None
        )
    except Fatal:
        cpu.frames.clear()
        result = "fatal"
    return result, calls, cpu.mem[DST - 16 : DST + 65552]


def direct(path, tuned=None):
    images = [Image(v + "-test", path) for v in ("gcc", "hot", "ir")]
    if tuned is not None:
        images.append(Image("ir-test", tuned))
    counts = Counter()

    def test(name, args, writes=(), setup=()):
        results = [probe(i, name, args, setup, writes) for i in images]
        for image, actual in zip(images[1:], results[1:]):
            if results[0] != actual:
                a = results[0]
                diff = next(
                    (k - 16 for k, (x, y) in enumerate(zip(a[2], actual[2])) if x != y),
                    None,
                )
                raise ValueError(
                    (image.tool, name, args, writes, setup, a[:2], actual[:2], diff)
                )
        counts[name] += 1

    region = DST + 4096
    heap = DST + 512
    for offset in (0, 4, 8, 12):
        for size in (
            0,
            4,
            20,
            24,
            28,
            32,
            60,
            64,
            68,
            124,
            128,
            132,
            256,
            1024,
            32768,
            32771,
        ):
            for flag in (0, 1):
                test(
                    "_Workspace_Handler_initialization",
                    [region + offset, size],
                    [(272, flag)],
                )
    for page in (0, 1, 3, 4, 8, 16, 32):
        for size in (0, 16, 20, 24, 32, 64, 1024, 32768):
            test("_Heap_Initialize", [heap, region, size, page])
    for page in (4, 8, 16):
        for size in (32, 128, 4096):
            init = [("_Heap_Initialize", [heap, region, size, page])]
            for amount in (
                0,
                1,
                3,
                4,
                7,
                8,
                15,
                16,
                24,
                32,
                64,
                size - 24,
                size - 16,
                size,
                0xFFFFFFF7,
                0xFFFFFFFF,
            ):
                test("_Heap_Allocate", [heap, amount], setup=init)
                test("_Workspace_Allocate_or_fatal_error", [amount], setup=init)
    for priority in range(256):
        test("_Thread_Set_priority", [region, priority], [(0x510, region + 1024)])
    for mode in (0, 1, 2, 3, 7, 16, 32, 0xFFFFFFFF):
        test("_Thread_Start", [region, 2, 0x100008, 0x1234, 17], [(4096 + 16, mode)])
        test("_Thread_queue_Initialize", [region, mode, 71, 8])
        test("_Objects_Handler_initialization", [mode, 4, 0])
    test("_Watchdog_Handler_initialization", [])
    for mp in (0, 1):
        for alloc, free in ((0, 0), (1, 0), (0, 1), (4, 8)):
            test(
                "_Thread_Handler_initialization",
                [1, 2, 0],
                [(0x120, alloc), (0x124, free), (0x390, mp)],
                [("_Heap_Initialize", [heap, region, 16384, 4])],
            )
    if tuned is not None:
        # Exercise both alignments of the paired store and several page
        # sizes, including non-powers of two and repeated splits.
        for offset in (0, 4, 8, 12):
            for page in (4, 8, 12, 16, 32):
                setup = [("_Heap_Initialize", [heap, region + offset, 16384, page])]
                test(
                    "_Thread_Handler_initialization",
                    [1, 2, 0],
                    [(0x120, 0), (0x124, 0), (0x390, 0)],
                    setup,
                )
                for amount in (17, 36, 511, 2, 2048, 0, 123, 12288):
                    test("_Heap_Allocate", [heap, amount], setup=setup)
                    setup.append(("_Heap_Allocate", [heap, amount]))
    return dict(counts)


if __name__ == "__main__":
    print(direct(Path(sys.argv[1])))
