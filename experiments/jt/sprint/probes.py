"""Check every entry of the raw, unit-stride and deferred wall strips."""

import json
from pathlib import Path
import sys
from experiments.next.direct import Probe, BASE
from experiments.pairs.direct import put


def verify(image):
    p = Probe(image)
    tex, light, screen = BASE, BASE + 4096, BASE + 16384
    p.mem[tex : tex + 256] = bytes(range(256))
    p.mem[light : light + 8192] = bytes(i % 256 for i in range(8192))
    for k, v in dict(
        colormaps=light,
        dc_source=tex,
        dc_colormap=light,
        centery=0,
        dc_yl=0,
        dc_x=0,
        dc_texturemid=0x8000,
        dc_iscale=65536,
    ).items():
        p.word(k, v)
    put(p, "columnofs", 0, 0)
    put(p, "columnofs", 1, 1)
    put(p, "ylookup", 0, screen)
    area = slice(screen - 16, screen + 64016)
    count = 0
    for n in range(1, 201):
        p.word("dc_yh", n - 1)
        for length in (0, 255):
            p.word("dc_postlength", length)
            expected = bytearray([165]) * 64032
            p.mem[area] = expected
            for i in range(n):
                j = i if length else i & 127
                expected[16 + 320 * i : 18 + 320 * i] = bytes([j, j])
            p.call("R_DrawColumnLow")
            assert p.mem[area] == expected, (n, length)
            count += 1
    # Exercise a queue miss with an already initialized pair table.
    p.word("ir_wallbase", light)
    p.word("dc_postlength", 0)

    def source(cpu):
        assert cpu.r[16:18] == [7, 19]
        cpu.r[16] = tex

    p.hook("R_GetColumn", source)
    for n in range(169):
        p.word("ir_used", 1)
        p.put(p.symbols["ir_commands"], 7, 19, 0, 0, n - 1, 65536, 0x8000, light)
        expected = bytearray([165]) * 64032
        p.mem[area] = expected
        for i in range(n):
            expected[16 + 320 * i : 18 + 320 * i] = bytes([i & 127]) * 2
        p.call("ir_flush")
        assert p.mem[area] == expected, n
        count += 1
    return count


if __name__ == "__main__":
    out = Path(sys.argv[1])
    count = verify(out / "sprint.640.1.json.elf")
    print(count, "linked column checks passed")
    (out / "columns.json").write_text(json.dumps(count) + "\n")
