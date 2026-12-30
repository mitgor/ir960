"""Audit matched controls, every frame and deterministic counters before reporting."""

import json
from pathlib import Path
import platform
import subprocess
import sys
from experiments.jt.doom.record import analyze, read, sha

IMAGES = {
    "plain": "plain",
    "o2": "o2",
    "o3": "o3",
    "prior": "new",
    "port": "new",
    "priorSwift": "hybrid-auto",
    "portSwift": "hybrid-auto",
}


def record(out):
    timing = out / "timing"
    ref = read(Path("results/swift.json"))
    archive = Path("results/jt-data.json")
    previous = read(archive)
    info = {
        "prior_ir960": "166ec84",
        "prior_ftlc": "17864652475cad8da4daf2b5b71571fd75eecd27",
        "ftlc": Path("ftlc.rev").read_text().strip(),
        "host": platform.machine(),
        "pypy": subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        "controls_sha256": sha(archive),
        "exporters": {p: sha(out / p / "front") for p in ("engine", "gzip")},
        "module_exporter": sha(out / "source/cross/ir960-front"),
        "patches": {
            p: sha(Path(p))
            for p in (
                "volatile.patch",
                "experiments/ten/module.patch",
                "ports/rtems/ten/layout.patch",
            )
        },
        "doom": {},
        "gzip": read(out / "gzip.json"),
        "rtems": read(out / "rtems.json"),
    }
    for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm"):
        info[k] = ref[k]
    for n in ("640", "2000"):
        old = previous["doom"][n]
        route = info["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        for v, baseline in IMAGES.items():
            r = runs[v] = analyze(timing, v, int(n), ref)
            saved = old["runs"][baseline]
            for k in ("image_sha256", "text_sha256", "window", "text_bytes"):
                assert r[k] == saved[k], (v, n, k)
            view = r["complete_3d"]
            for k in (
                "steps",
                "frames",
                "median_steps",
                "imiss",
                "dmiss_rd",
                "dmiss_wr",
            ):
                assert view[k] == saved["complete_3d"][k], (v, n, k)
            print(
                n,
                v,
                r["text_bytes"],
                view["median_steps"],
                round(view["median_host_fps"], 2),
                round(view["imiss"] / view["frames"]),
                round((view["dmiss_rd"] + view["dmiss_wr"]) / view["frames"]),
            )
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
