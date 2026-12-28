"""Exercise both sides of the JT runtime guards on the actual linked routines."""

import struct

from bench import DST, SRC, LIGHT, Image, source, blank, light


def check(root):
    image = Image("new", root)
    cpu = image.cpu
    copies = columns = 0
    for start in (64, 72):
        for delta in (-32, -24, -16, -8, 0, 8, 16, 24, 32):
            # An eight-byte overlap must see data written by the previous pair.
            # Compare the sequence of pair operations, including both boundaries.
            dest = start + delta
            expected = bytearray(source)
            for i in range(0, 64000, 8):
                expected[dest + i : dest + i + 8] = expected[start + i : start + i + 8]
            cpu.mem[DST : DST + len(source)] = source
            cpu.r = [0] * 36
            cpu.r[1], cpu.r[31] = 0x300000, 0x300000 - 64
            cpu.r[16:18] = [DST + dest, DST + start]
            cpu.run(image.sym["_doom_screen_copy"], 2000000)
            assert cpu.mem[DST : DST + len(source)] == expected, (start, delta)
            assert not cpu.frames
            copies += 1

    param = 0x260000
    for off in range(4):
        for gap in (1, 2, 7):
            for n in (7, 8, 9, 15, 16, 17, 200):
                for post in (0, 1, 128):
                    expected = bytearray(blank)
                    for i in range(n):
                        frac = (0xFFF98000 + i * 0x129FF) & 0xFFFFFFFF
                        k = (frac if frac < 2**31 else frac - 2**32) >> 16
                        k = min(max(k, 0), post - 1) if post else k & 127
                        pos = 16 + off + 320 * i
                        expected[pos] = expected[pos + gap] = light[source[k]]
                    args = struct.pack(
                        "<8I",
                        DST + off,
                        DST + off + gap,
                        SRC,
                        LIGHT,
                        0xFFF98000,
                        0x129FF,
                        n,
                        post,
                    )
                    cpu.mem[param : param + len(args)] = args
                    image.execute("doom_column_c", [param], None, expected)
                    assert cpu.mem[param : param + len(args)] == args and not cpu.frames
                    columns += 1
    return dict(copy_overlap=copies, column_alignment=columns)
