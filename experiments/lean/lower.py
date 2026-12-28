"""Reviewed IR960 low-detail renderer schedules."""

import json
import sys
from pathlib import Path
from experiments.lean import wall, plane
from experiments.six.record import sha
from validate import require

passes = {
    "R_RenderSegLoop": wall.segments,
    "R_DrawColumnLow": wall.columns,
    "R_DrawPlanes": plane.planes,
    "R_MapPlane": plane.project,
    "R_DrawSpanLow": plane.spans,
}
inputs = [
    *(f"fast/{name}.fast.s" for name in passes),
    "fast/fast.o",
    "median/R_GetColumn.median.s",
]


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for path in inputs:
        require(sha(root / path) == pins[path], path)
    return {
        name: fn((root / f"fast/{name}.fast.s").read_text())
        for name, fn in passes.items()
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "lean" / (name + ".lean.s")).write_text(code)
