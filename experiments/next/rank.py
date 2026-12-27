"""One vote per retired instruction across the two original profiling scripts."""

import json
import sys
from pathlib import Path

from prepare import units

out = Path(sys.argv[1])
prev = json.loads(Path("results/three.json").read_text())["doom"]
compiled = set(
    json.loads(Path("results/engine.json").read_text())["direct"]["cases_per_compiler"]
)
compiled.update(json.loads(Path("experiments/ten/reviewed.json").read_text()))
assert len(compiled) == 20
cost = {}
for n in (168, 2000):
    r = json.loads((out / f"final.{n}.1.json").read_text())
    old = prev[str(n)]["runs"]["final"]
    assert r["image_sha256"] == old["image_sha256"]
    assert r["per_frame_window"]["steps"] == old["steps_per_frame"]
    assert sum(x["insns"] for x in r["functions"]) == r["window"]["steps"]
    for x in r["functions"]:
        name = x["name"].removeprefix("_")
        if name in compiled:
            continue
        row = cost.setdefault(name, {"168": 0, "2000": 0, "total": 0})
        row[str(n)] += x["insns"]
        row["total"] += x["insns"]
order = sorted(cost, key=lambda k: -cost[k]["total"])
# The platform's frame-delivery callback is outside the engine sources.
selected = [k for k in order if k != "doom_nl_DG_DrawFrame"][:10]
print("Remaining engine top ten", selected)
assert selected == list(units.values())
(out / "ranking.json").write_text(
    json.dumps({k: cost[k] for k in order}, indent=2) + "\n"
)
