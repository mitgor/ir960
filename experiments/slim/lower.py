"""Checked late lowering for the low-detail v20 renderer."""

import json
import sys
from pathlib import Path
from experiments.slim import wall, planes
from experiments.six.record import sha
from validate import require

passes = {
    "R_RenderSegLoop": wall.segments,
    "R_DrawColumnLow": wall.columns,
    "R_DrawMaskedColumn": wall.masked,
    "R_DrawPlanes": planes.sweep,
    "R_MapPlane": planes.project,
    "R_DrawSpanLow": str,
}
inputs = {
    name: (
        f"lean/{name}.lean.s"
        if name != "R_DrawMaskedColumn"
        else "fast/R_DrawMaskedColumn.fast.s"
    )
    for name in passes
}


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for name in [*inputs.values(), "lean/lean.o", "median/R_GetColumn.median.s"]:
        require(sha(root / name) == pins[name], name)
    output = {
        name: fn((root / inputs[name]).read_text()) for name, fn in passes.items()
    }

    # Offsets from two sweeps of the diagnostic line trace. Keep the
    # established link order. Only the gap before R_DrawSpanLow changes.
    for k, gap in zip(
        (
            "R_DrawColumnLow",
            "R_DrawSpanLow",
            "R_DrawMaskedColumn",
            "R_RenderSegLoop",
            "R_DrawPlanes",
        ),
        (6656, 1424, 1760, 1376, 5936),
    ):
        output[k] = output[k].replace(".text\n", f".text\n.space {gap}\n", 1)
    output["R_RenderSegLoop"] = output["R_RenderSegLoop"].replace(
        ".space 7952", ".space 4544"
    )
    output["R_DrawPlanes"] += ".data\n.space 368\n"
    return output


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "slim" / (name + ".slim.s")).write_text(code)
