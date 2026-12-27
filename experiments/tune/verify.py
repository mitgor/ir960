"""Stop immediately if a timed run or independent route diverges."""

import hashlib
import json
import sys
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


out = Path(sys.argv[1])
v, n, trial = sys.argv[2].split(".")
key = Path(sys.argv[3])
prior = json.loads(Path("results/top10.json").read_text())
run = json.loads((out / (sys.argv[2] + ".json")).read_text())
assert run["status"] == "stopped at frame limit" and run["frames"] == int(n)
assert run["warm"] == 8 and run["elapsed_ns"] > 0
assert run["wad_sha256"] == prior["wad_sha256"]
assert sha(out / (v + ".o")) == run["image_sha256"]
if v in ("gcc10", "gcc20", "ir20", "mix"):
    assert run["image_sha256"] == prior["doom"]["168"]["runs"][v]["image_sha256"]
if v in ("seven", "tuned"):
    prev = json.loads(Path("results/tune.json").read_text())
    assert run["image_sha256"] == prev["doom"]["168"]["runs"][v]["image_sha256"]
if v == "control":
    assert (
        run["image_sha256"]
        == json.loads(Path("results/engine.json").read_text())["doom"]["168"]["runs"][
            "control"
        ]["image_sha256"]
    )
frames = run["per_frame"]
assert (
    len(frames) == int(n)
    and sum(x["steps"] for x in frames[8:]) == run["window"]["steps"]
)
if n in ("512", "640"):
    ref = json.loads((out / f"control.{n}.1.json").read_text())
    assert [x["hash"] for x in frames] == [x["hash"] for x in ref["per_frame"]]
else:
    row = prior["doom"][n]
    assert sha(key) == row["keys_sha256"]
    assert (
        hashlib.sha256("".join(x["hash"] for x in frames).encode()).hexdigest()
        == row["hashes_sha256"]
    )
    if v in ("ir20", "gcc10"):
        assert run["per_frame_window"]["steps"] == row["runs"][v]["per_frame"]["steps"]
print(
    v,
    n,
    round(run["per_frame_window"]["steps"], 2),
    round((int(n) - 8) * 1e9 / run["elapsed_ns"], 2),
    "host FPS",
)
