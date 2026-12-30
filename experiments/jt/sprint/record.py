"""Audit the linked controls, both complete chronological routes and all trials."""

import json
from pathlib import Path
import platform
import subprocess
import sys
from experiments.jt.doom.record import analyze, read, sha


def record(out):
    ref = read(Path("results/swift.json"))
    archive = Path("results/ftlc053.json")
    previous = read(archive)
    checks = out / "verify"
    details = {
        name: read(checks / (name + ".json"))["swift"] for name in ("renderer", "extra")
    }
    details["private"] = read(checks / "cache.json")
    assert details["private"] == ref["cache_checks"]
    assert details["renderer"] == ref["renderer_checks"]["swift"]
    assert details["extra"] == ref["additional_checks"]["swift"]
    details["all_column_heights"] = read(out / "columns.json")
    assert details["all_column_heights"] == 569
    info = {
        "previous": "8a36e2d",
        "controls_sha256": sha(archive),
        "host": platform.machine(),
        "pypy": subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        "order": read(out / "order.json"),
        "direct": details,
        "gzip": read(out / "gzip.json"),
        "doom": {},
    }
    for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm"):
        info[k] = ref[k]
    for n in ("640", "2000"):
        old = previous["doom"][n]
        route = info["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        matched = None
        for v in ("o3", "portSwift", "sprint"):
            r = runs[v] = analyze(out, v, int(n), ref, count=3)
            if v != "sprint":
                saved = old["runs"][v]
                for k in ("image_sha256", "text_sha256", "window", "text_bytes"):
                    assert r[k] == saved[k], (v, n, k)
            view = r["complete_3d"]
            frames = [
                f
                for f in read(out / f"{v}.{n}.1.json")["per_frame"][8:]
                if f["render_steps"]
            ]
            ids = [f["frame"] for f in frames]
            if matched is None:
                matched = ids
            assert ids == matched and len(ids) == view["frames"]
            view["below_300k"] = sum(f["steps"] < 300000 for f in frames)
            print(
                n,
                v,
                r["text_bytes"],
                view["median_steps"],
                view["below_300k"],
                round(view["median_host_fps"], 2),
                round(view["imiss"] / len(ids)),
                round((view["dmiss_rd"] + view["dmiss_wr"]) / len(ids)),
                [round(f, 2) for f in view["host_fps"]],
            )
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
