"""Audit controls, code placement and view-level results for both rounds."""

import json
from pathlib import Path
import platform
import re
import sys

from experiments.jt.doom.record import analyze, read, sha

controls = ("plain", "o2", "o3", "jt", "hybrid")
variants = controls + ("cost", "layout", "placed")


def sections(path):
    entries = re.findall(r"^ \.text\s+(0x\w+)\s+(0x\w+) (\S+)$", path.read_text(), re.M)
    return {
        Path(obj).name.split(".")[0]: (int(addr, 16), int(size, 16))
        for addr, size, obj in entries
    }


def check_layout(out):
    base = out.parent
    reference = sections(base / "jtbench/jt.map")
    swift = sections(base / "swift/swift.map")
    for v in ("cost", "layout", "placed"):
        linked = sections(out / f"{v}.map")
        assert len(linked) == 30 and set(reference) == set(linked)
        for key in (
            "R_DrawColumnLow",
            "R_DrawSpanLow",
            "R_MapPlane",
            "R_DrawSprite",
            "R_DrawPlanes",
        ):
            if v == "placed":
                assert linked[key] == swift[key]
            if v == "layout":
                assert linked[key] == reference[key]


def record(out):
    prior = Path("results/jt-doom.json")
    previous = read(prior)
    ref = read(Path("results/swift.json"))
    check_layout(out)
    info = {k: ref[k] for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm")}
    info.update(
        prior_sha256=sha(prior),
        host=platform.machine(),
        direct=read(out / "direct.json"),
        doom={},
    )
    for n in ("640", "2000"):
        old = previous["doom"][n]
        route = info["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        for v in variants:
            row = runs[v] = analyze(out, v, int(n), ref)
            if v in controls:
                for key in ("image_sha256", "text_sha256", "window"):
                    assert row[key] == old["runs"][v][key], (n, v, key)
            f = row["complete_3d"]
            print(
                n,
                v,
                row["text_bytes"],
                f["median_steps"],
                round(f["steps_per_frame"]),
                *(round(f[k] / f["frames"]) for k in ("imiss", "dmiss_rd", "dmiss_wr")),
                round(f["median_host_fps"], 2),
            )
        for a, b in (("cost", "layout"), ("hybrid", "placed")):
            left, right = [read(out / f"{v}.{n}.1.json")["per_frame"] for v in (a, b)]
            assert [f["steps"] for f in left] == [f["steps"] for f in right]
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
