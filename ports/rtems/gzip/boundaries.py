"""Exercise the actual tuned i960 object separately from the measured runs."""

import gzip
from pathlib import Path
import random
import sys
import zlib

from bench import Image

SRC, PACK, DST, SCRATCH = 0x200000, 0x210000, 0x220000, 0x230000


def inputs():
    rng = random.Random(960)
    for n in (
        0,
        1,
        2,
        3,
        4,
        7,
        8,
        15,
        16,
        31,
        32,
        63,
        64,
        127,
        128,
        255,
        256,
        257,
        258,
        259,
        260,
        4095,
        4096,
    ):
        yield b"A" * n
        yield bytes(rng.getrandbits(8) for _ in range(n))
    yield bytes(range(256)) * 16
    # Short distances can feed bytes written inside the same four-byte
    # group. Vary start lane and tail length independently.
    for distance in range(1, 9):
        for lane in range(4):
            for tail in range(4):
                yield b"\xfe" * lane + (bytes(range(distance)) * 270)[: 264 + tail]


def check(root):
    img = Image("tuned", root)
    cpu = img.cpu
    mem = cpu.mem

    def call(op, src, n, dst):
        cpu.r = [0] * 36
        cpu.r[1], cpu.r[31] = 0x300000, 0x300000 - 64
        cpu.r[16:20] = [src, n, dst, SCRATCH]
        cpu.r[24:29] = list(range(100, 105))
        cpu.run(img.sym["_ir_gz_" + op], 2000000)
        if cpu.r[24:29] != list(range(100, 105)):
            raise ValueError(f"{op} clobbered saved registers")
        return cpu.r[16]

    def decode(size, data):
        mem[DST : DST + 4100] = b"\xa5" * 4100
        if call("decode", PACK, size, DST) != 1 or mem[DST : DST + len(data)] != data:
            raise ValueError(f"failed decode of {len(data)} bytes")
        end = DST + len(data)
        padded = (end + 3) & ~3
        if any(mem[end:padded]) or mem[padded : padded + 4] != b"\xa5" * 4:
            raise ValueError("incorrect output padding")
        mem[PACK + size - 8] ^= 1
        if call("decode", PACK, size, DST):
            raise ValueError("accepted corrupt CRC")

    for count, data in enumerate(inputs(), 1):
        mem[SRC : SRC + len(data)] = data
        mem[PACK : PACK + 8196] = b"\xa5" * 8196
        size = call("encode", SRC, len(data), PACK)
        if not 20 <= size <= 8192 or gzip.decompress(mem[PACK : PACK + size]) != data:
            raise ValueError(f"failed encode of {len(data)} bytes")
        if mem[PACK + 8192 : PACK + 8196] != b"\xa5" * 4:
            raise ValueError("overran compressed buffer")
        decode(size, data)
    data = b"external fixed block " * 180
    z = zlib.compressobj(6, zlib.DEFLATED, 31, 8, zlib.Z_FIXED)
    member = z.compress(data) + z.flush()
    mem[PACK : PACK + len(member)] = member
    decode(len(member), data)
    print(
        f"Checked {count} i960 round trips, one external member and {count + 1} bad CRCs"
    )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
