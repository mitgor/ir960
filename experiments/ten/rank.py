"""Profile the workloads together. One dynamic instruction has one vote."""

import json
import sys
from pathlib import Path

from prepare import names

out = Path(sys.argv[1])
previous = set(
    json.loads(Path("results/engine.json").read_text())["direct"]["cases_per_compiler"]
)
cost = {}
for n in (168, 2000):
    run = json.loads((out / f"full-{n}-1.json").read_text())
    assert sum(x["insns"] for x in run["functions"]) == run["window"]["steps"]
    for x in run["functions"]:
        name = x["name"].removeprefix("_")
        if name in previous:
            continue
        row = cost.setdefault(name, {"168": 0, "2000": 0, "total": 0})
        row[str(n)] += x["insns"]
        row["total"] += x["insns"]
ranking = sorted(cost, key=lambda k: -cost[k]["total"])
print("Remaining GCC top ten", ranking[:10])
assert set(ranking[:10]) == set(names)
(out / "ranking.json").write_text(
    json.dumps({k: cost[k] for k in ranking}, indent=2) + "\n"
)
