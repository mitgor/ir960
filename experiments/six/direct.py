"""Exercise the renderer with independent geometry and clipping references."""

import json
import sys
from pathlib import Path

from bench import DST, SRC, blank, source
from bench import Image as Kernel
from experiments.four.direct import check
from experiments.tune.direct import Image, walls


def memory(out, variant):
    """Cover both halves of a 16-byte alignment and every bulk remainder."""
    im = Kernel(variant, out)
    trace = []
    if variant == "candidate":
        im.cpu.trace_memory = lambda op, addr: trace.append((op, addr))
    widths = {0x80: 1, 0x82: 1, 0x90: 4, 0x92: 4, 0x98: 8, 0x9A: 8, 0xB0: 16, 0xB2: 16}

    def audit(dst, n, src=None):
        if variant != "candidate":
            return
        read = written = 0
        for op, addr in trace:
            width = widths[op]
            assert addr % width == 0, (op, addr)
            if op & 2:
                assert addr == dst + written
                written += width
            else:
                assert src is not None and addr == src + read
                read += width
        assert written == n and read == (n if src is not None else 0)
        trace.clear()

    fills = copies = 0
    for off in range(16):
        for count in range(145):
            # A non-uniform signed int catches missing byte truncation.
            value = 0x8155AB00 | ((count * 13 + off) & 255)
            expected = bytearray(blank)
            expected[16 + off : 16 + off + count] = bytes([value & 255]) * count
            im.execute("doom_nl_memset", [DST + off, value, count], DST + off, expected)
            audit(DST + off, count)
            fills += 1
    for off in (0, 4, 8, 12):
        for shift in (0, 4, 8, 12):
            expected = bytearray(blank)
            expected[16 + off : 16 + off + 64000] = source[shift : shift + 64000]
            im.execute("doom_screen_copy", [DST + off, SRC + shift], None, expected)
            audit(DST + off, 64000, SRC + shift)
            copies += 1
    return dict(fills=fills, copies=copies)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    direct = {}
    for variant in ("candidate", "previous", "gcc30", "sixcc"):
        elf = out / f"{variant}.168.1.json.elf"
        direct[variant] = dict(
            walls=walls(Image(elf)), renderer=check(elf), memory=memory(out, variant)
        )
        print(variant, direct[variant])
    (out / "renderer.json").write_text(json.dumps(direct, indent=2) + "\n")
