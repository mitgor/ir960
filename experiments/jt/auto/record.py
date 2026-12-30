"""Audit selected addresses and compare identical view and instruction series."""

import json
from pathlib import Path
import platform
import subprocess
import sys
from tools.cache_order import objects

from experiments.jt.doom.record import analyze, read, sha
from experiments.jt.auto.trace import STARTS

CONTROLS = ("cost", "layout", "hybrid", "placed")
PAIRS = (("cost", "layout", "cost-auto"), ("hybrid", "placed", "hybrid-auto"))


def placements(out, v):
    plan = read(out / (v + ".plan.json"))
    rows = list(objects(out / (v + "-auto.map"), out.parent / "six"))
    assert [r[0] for r in rows] == plan["order"] and len(rows) == 30
    end = 0
    for name, start, size, align in rows:
        assert start == (end + align - 1) // align * align, name
        end = start + size
    assert end * 16 == plan["span_bytes"]
    plan["trace_sha256"] = sha(out / (v + ".lines"))
    return plan


def record(out):
    prior = Path("results/jt-cost.json")
    previous = read(prior)
    ref = read(Path("results/swift.json"))
    info = {k: ref[k] for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm")}
    training = [i for start in STARTS for i in range(start, start + 4)]
    info.update(
        prior_sha256=sha(prior),
        host=platform.machine(),
        pypy=subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        training_frames_640=training,
        plans={v: placements(out, v) for v, _, _ in PAIRS},
        doom={},
    )
    for n in ("640", "2000"):
        old = previous["doom"][n]
        route = info["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        for original, manual, auto in PAIRS:
            base = None
            for v in (original, manual, auto):
                row = runs[v] = analyze(out, v, int(n), ref)
                if v in CONTROLS:
                    for key in ("image_sha256", "text_sha256", "window"):
                        assert row[key] == old["runs"][v][key], (n, v, key)
                else:
                    assert (
                        row["text_bytes"]
                        == info["plans"][original]["span_bytes"]
                        <= runs[original]["text_bytes"]
                    )
                frames = read(out / f"{v}.{n}.1.json")["per_frame"]
                steps = [(f["steps"], f.get("render_steps")) for f in frames]
                if base is None:
                    base = steps
                assert steps == base, (n, v)
                if n == "640":
                    assert all(frames[i - 1]["render_steps"] for i in training)
                    row["training_imiss"] = sum(
                        frames[i - 1]["imiss"] for i in training
                    )
                f = row["complete_3d"]
                print(
                    n,
                    v,
                    row["text_bytes"],
                    f["median_steps"],
                    *(
                        round(f[k] / f["frames"])
                        for k in ("imiss", "dmiss_rd", "dmiss_wr")
                    ),
                    round(f["median_host_fps"], 2),
                )
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
