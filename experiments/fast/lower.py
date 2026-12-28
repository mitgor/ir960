"""Late IR960 schedules for the pinned low-detail engine."""

import json
import sys
from pathlib import Path
from experiments.fast import flats, objects
from experiments.six.record import sha
from validate import require

passes = {
    "median/R_DrawPlanes.median.s": lambda s: objects.index(flats.planes(s)),
    "median/R_MapPlane.median.s": flats.project,
    "median/R_DrawSpanLow.median.s": flats.spans,
    "median/R_RenderSegLoop.median.s": objects.walls,
    "median/R_DrawColumnLow.median.s": objects.posts,
    "views/R_DrawMaskedColumn.view.s": objects.masked,
    "next/R_DrawSprite.four.s": objects.sprites,
}
inputs = [*passes, "median/median.o"]


def generate(root):
    pins = json.loads(Path(__file__).with_name("reviewed.json").read_text())
    for path in inputs:
        require(sha(root / path) == pins[path], path)
    return {
        Path(p).name.split(".")[0]: fn((root / p).read_text())
        for p, fn in passes.items()
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name, code in generate(root).items():
        (root / "fast" / (name + ".fast.s")).write_text(code)
