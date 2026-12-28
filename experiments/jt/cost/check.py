"""Focused functional tests for the actual linked fill and packed decoder."""

import gzip
from pathlib import Path
import random
import sys
import zlib

from bench import DST, Image, blank
from ports.rtems.gzip.boundaries import PACK, SCRATCH


def fills(directory):
    image = Image("cost", directory)
    count = 0
    for start in range(8):
        for size in (*range(100), 127, 128, 129, 255, 256, 257, 1023, 4095):
            for value in (0, 0x80, 0xFFFFFFFF, 0x123456AB):
                expected = bytearray(blank)
                expected[16 + start : 16 + start + size] = bytes([value & 255]) * size
                image.execute(
                    "doom_nl_memset", [DST + start, value, size], DST + start, expected
                )
                count += 1
    print(count, "guarded fills verified")


def members(directory):
    img = Image("tuned", directory)
    c = img.cpu
    rng = random.Random(960)
    total = 0
    for distance in (*range(1, 34), 63, 64, 65, 127, 255, 256, 257):
        pattern = bytes(rng.randrange(256) for _ in range(distance))
        for lane in range(4):
            for tail in range(4):
                data = b"\xfe" * lane + (pattern * 1024)[: 1020 + tail]
                z = zlib.compressobj(6, zlib.DEFLATED, 31, 8, zlib.Z_FIXED)
                member = z.compress(data) + z.flush()
                assert member[10] & 7 == 3 and gzip.decompress(member) == data
                c.mem[PACK : PACK + len(member)] = member
                c.mem[DST - 4 : DST + 4100] = b"\xa5" * 4104
                c.r = [0] * 36
                c.r[1], c.r[31] = 0x300000, 0x300000 - 64
                c.r[16:20] = [PACK, len(member), DST, SCRATCH]
                c.run(img.sym["_ir_gz_decode"], 2000000)
                assert c.r[16] == 1 and c.mem[DST : DST + len(data)] == data
                end = DST + len(data)
                padded = (end + 3) & ~3
                assert not any(c.mem[end:padded])
                assert c.mem[DST - 4 : DST] == c.mem[padded : padded + 4] == b"\xa5" * 4
                total += 1
    print(total, "external fixed members verified")


if __name__ == "__main__":
    fills(Path(sys.argv[1]))
    members(Path(sys.argv[2]))
