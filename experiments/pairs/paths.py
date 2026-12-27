"""Read guest PC counts at frame boundaries in a separate, untimed replay."""

import json
import os
import sys
from pathlib import Path


def main():
    directory, n, key = sys.argv[1:]
    root = Path(os.environ["I960_ROOT"])
    out = Path(directory)
    source = root / "docs/research/i960-doom-offline-profiler/tools/doomrun.py"
    dest = out / f"paths.{n}.json"
    sys.argv = [
        str(source),
        "--image",
        str(out / "pairs.o"),
        "--ld",
        str(out / "ld"),
        "--nm",
        str(out / "nm"),
        "--frames",
        n,
        "--warm",
        "8",
        "--cache",
        "--wad",
        str(Path(os.environ["I960_WORK"]) / "wad-pinned/freedoom1.wad"),
        "--keys",
        Path(key).read_text().strip(),
        "--out",
        str(dest),
    ]
    snapshots = []
    labels = (
        "_AM_drawWalls",
        "LAM_drawWalls_b0_done",
        "LAM_drawWalls_b0_miss",
        "LAM_drawWalls_b0_bypass",
        "_R_RenderPlayerView",
    )

    def snapshot(cpu, symbols, base):
        snapshots.append([cpu.cnt[(symbols[k] - base) // 4] for k in labels])

    marker = "        state['per_frame'].append("
    program = source.read_text()
    assert program.count(marker) == 1
    program = program.replace(
        marker, "        if f > a.warm: read_counts(c,sym,TEXT)\n" + marker
    )
    scope = {"__name__": "__main__", "__file__": str(source), "read_counts": snapshot}
    exec(compile(program, str(source), "exec"), scope)
    # The standalone profiler flushes its file at process exit on PyPy.
    replay = scope["out"]
    base = json.loads((out / f"pairs.{n}.1.json").read_text())
    assert all(
        replay[k] == base[k]
        for k in ("per_frame", "window", "image_sha256", "wad_sha256")
    )
    assert len(snapshots) == int(n) - 8
    types = []
    prev = [0] * len(labels)
    for row in snapshots:
        walls, hit, miss, bypass, view = [x - y for x, y in zip(row, prev)]
        assert walls == hit + miss + bypass and walls + view == 1
        types.append("view" if view else "hit" if hit else "miss" if miss else "bypass")
        prev = row
    counters = {}
    for k in (
        "LR_DrawSpanLow_b5_packed",
        "LR_DrawColumnLow_b5_pair_post",
        "LR_DrawColumnLow_b5_pair_run",
        "LR_DrawColumnLow_b5_pair_old",
    ):
        counters[k] = scope["cpu"].cnt[(scope["sym"][k] - scope["TEXT"]) // 4]
    report = {"counter_visits": counters}
    for typ in ("view", "hit", "miss", "bypass", "automap"):
        indices = [
            i + 8
            for i, t in enumerate(types)
            if t == typ or (typ == "automap" and t != "view")
        ]
        part = {"frames": len(indices)}
        for v in ("gcc30", "cross", "compiler", "pairs"):
            run = json.loads((out / f"{v}.{n}.1.json").read_text())
            part[v] = sum(run["per_frame"][i]["steps"] for i in indices)
        report[typ] = part
    (out / f"coverage.{n}.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
