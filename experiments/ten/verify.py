"""Fail immediately on an incomplete replay, different pixels or a missed target."""

import hashlib
import json
import os
import sys
from pathlib import Path

from prepare import names

out = Path(sys.argv[1])
v, n, trial = sys.argv[2:]


def sha(data):
    return hashlib.sha256(data).hexdigest()


prior = json.loads(Path("results/engine.json").read_text())["doom"][n]
f = out / f"{v}-{n}-{trial}.json"
r = json.loads(f.read_text())
assert (
    r["status"] == "stopped at frame limit" and r["frames"] == int(n) and r["warm"] == 8
)
assert r["elapsed_ns"] > 0 and r["wad_sha256"] == prior["wad_sha256"]
keys = (
    Path(os.environ["I960_ROOT"])
    / "docs/research/i960-doom-offline-profiler/tools"
    / ("keys.txt" if n == "168" else "keys3.txt")
)
assert sha(keys.read_bytes()) == prior["keys_sha256"]
assert sha((out / (v + ".o")).read_bytes()) == r["image_sha256"]
frames = r["per_frame"]
assert (
    len(frames) == int(n)
    and sha("".join(f["hash"] for f in frames).encode()) == prior["hashes_sha256"]
)
assert sum(f["steps"] for f in frames[8:]) == r["window"]["steps"]
if v == "full":
    assert r["image_sha256"] == prior["runs"]["full"]["image_sha256"]
    assert r["per_frame_window"]["steps"] == prior["runs"]["full"]["steps"]
else:
    base = json.loads((out / f"full-{n}-1.json").read_text())
    mapping = Path(str(f) + ".elf.map").read_text().splitlines()
    for name in names:
        (address,) = [int(s.split()[0], 16) for s in mapping if s.endswith(" _" + name)]
        assert address >= 0x100000 + prior["runs"]["full"]["text_bytes"], (
            name,
            hex(address),
        )

        def count(run):
            return sum(
                x["entries"] for x in run["functions"] if x["name"] == "_" + name
            )

        assert count(r) == count(base), (name, count(r), count(base))
print(
    v,
    n,
    round(r["per_frame_window"]["steps"], 2),
    round(r["window_frames"] * 1e9 / r["elapsed_ns"], 2),
    "host FPS",
)
