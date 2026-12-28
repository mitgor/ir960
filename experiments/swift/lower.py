"""Checked late passes on the reviewed low-detail renderer."""

import json
import re
import sys
from pathlib import Path
from experiments.swift import planes, wall, fill
from experiments.six.record import sha
from validate import require

passes = {
    "P_RunThinkers": fill.thinkers,
    "doom_nl_memset": fill.clear,
    "R_RenderSegLoop": wall.segments,
    "R_DrawColumnLow": wall.columns,
    "R_DrawMaskedColumn": wall.masked,
    "R_DrawPlanes": planes.sweep,
    "R_MapPlane": planes.project,
    "R_DrawSpanLow": planes.spans,
    "V_DrawPatch": wall.patch,
    "R_StoreWallRange": wall.store,
}


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for name, digest in pins.items():
        require(sha(root / name) == digest, name)
    output = {}
    for k, fn in passes.items():
        (path,) = [n for n in pins if Path(n).name.split(".")[0] == k]
        s = (root / path).read_text()
        output[k] = fn(s)
    # Two-way cache placement from an offline instruction trace.
    # Combine existing dead space with each gap modulo one set cycle.
    offsets = {
        "doom_nl_memset": 7520,
        "R_DrawColumnLow": 6144,
        "ir_tier": 6352,
        "ir_clipped": 0,
        "R_DrawSpanLow": 4432,
        "ir_bulk": 4448,
        "R_MapPlane": 3872,
        "ir_project": 32,
        "R_DrawMaskedColumn": 1040,
        "R_RenderSegLoop": 3392,
        "V_DrawPatch": 1424,
        "R_StoreWallRange": 5680,
        "R_DrawPlanes": 6832,
        "P_RunThinkers": 608,
    }
    for name, gap in offsets.items():
        (key,) = [k for k, code in output.items() if f"\n_{name}:\n" in code]
        code = output[key]
        if name == key:
            marker = ".text\n"

            prefix = re.match(r"^\.text\n((?:\.space \d+\n)*)", code)
            prev = sum(map(int, re.findall(r"\d+", prefix.group(1))))
            code = marker + code[prefix.end() :]
            gap = (gap + prev) % 8192
        else:
            marker = f".globl _{name}\n"
        assert marker in code
        if gap:
            code = code.replace(marker, marker + f".space {gap}\n", 1)
        output[key] = code
    output["R_DrawPlanes"] += ".data\n.space 3408\n"
    return output


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "swift" / (name + ".swift.s")).write_text(code)
