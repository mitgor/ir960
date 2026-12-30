"""Plan the private COMMON symbols of the reviewed Swift + JT image."""

import json
from pathlib import Path
import re
import sys
from tools.data_order import solve


def private(out):
    start = out / "hybrid-auto.640.train.json.elf.map"
    text = start.read_text()
    [(base, length)] = re.findall(r"^ COMMON\s+(0x\w+)\s+(0x\w+) ", text, re.M)
    fields = re.findall(r"^(_ir_\w+)\s+(0x\w+)\s+", text, re.M)
    symbols = dict(
        (name, int(pos, 16))
        for pos, name in re.findall(
            r"^(\w+) B (_ir_\w+)$", (out / "hybrid-auto.sym").read_text(), re.M
        )
    )
    rows = sorted((symbols[name], int(size, 16), name) for name, size in fields)
    assert len(rows) == 43 and rows[0][0] == int(base, 16)
    assert rows[-1][0] + rows[-1][1] == int(base, 16) + int(length, 16)
    # This pinned assembler uses 4-byte alignment for counters and 16 for arrays.
    return [(addr, size, 4 if size == 4 else 16, name) for addr, size, name in rows]


def plan(out):
    rows = private(out)
    result = solve(rows, (out / "hybrid-auto.refs").read_bytes())
    print(result)
    data = {name: (size, align) for _, size, align, name in rows}
    lines = [".section .bss"]
    addr = rows[0][0]
    addresses = result["addresses"] = {}
    for name in result["order"]:
        size, align = data[name]
        addr = (addr + align - 1) & -align
        addresses[name] = addr
        lines.extend(
            [
                f".align {align.bit_length() - 1}",
                f".globl {name}",
                name + ":",
                f".space {size}",
            ]
        )
        addr += size
    assert addr - rows[0][0] == result["predicted"][2]
    (out / "banks.s").write_text("\n".join(lines) + "\n")
    (out / "banks.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    plan(Path(sys.argv[1]))
