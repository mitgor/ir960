"""Reconcile each timed process with the common frame oracle and prior build."""

import json
from pathlib import Path
import platform
import sys
import subprocess
from experiments.jt.doom.record import analyze, read, sha
from experiments.jt.compact.record import check_entries


def record(out, rt):
    ref = read(Path("results/swift.json"))
    archive = Path("results/jt-compact.json")
    old = read(archive)
    checks = out / "verify"
    details = {k: read(checks / (k + ".json"))["swift"] for k in ("renderer", "extra")}
    details["private"] = read(checks / "cache.json")
    assert all(v == old["direct"][k] for k, v in details.items())
    details["next"] = read(out / "checked.json")
    assert all(details["next"][k] == v for k, v in old["direct"]["compact"].items())
    assert {k: details["next"][k] for k in ("palettes", "clips", "animations")} == dict(
        palettes=128, clips=321, animations=128
    )
    result = dict(
        previous="a0fb296",
        archive_sha256=sha(archive),
        host=platform.machine(),
        pypy=subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        order=read(out / "order.json"),
        checks=details,
        entries=check_entries(out / "next.640.1.json.elf"),
        trials=[
            line.split()[4:]
            for line in Path("experiments/jt/next/time.sh").read_text().splitlines()
            if line.startswith("bash ")
        ],
        doom={},
        kernel=read(rt / "kernel.json"),
        gzip=read(rt / "gzip.json"),
        gzip_inputs=read(rt / "codec/results.json")["inputs"],
    )
    for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm"):
        result[k] = ref[k]
    for n in ("640", "2000"):
        prior = old["doom"][n]
        route = result["doom"][n] = {
            k: prior[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        matched = None
        for key in ("o3", "compact", "full", "next"):
            r = runs[key] = analyze(out, key, int(n), ref, count=3)
            if key in ("compact", "o3"):
                saved = prior["runs"][key]
                for k in ("image_sha256", "text_sha256", "window", "text_bytes"):
                    assert r[k] == saved[k], (key, n, k)
                for k in ("median_steps", "steps", "imiss", "dmiss_rd", "dmiss_wr"):
                    assert r["complete_3d"][k] == saved["complete_3d"][k], (key, n, k)
            view = r["complete_3d"]
            frames = [
                f
                for f in read(out / f"{key}.{n}.1.json")["per_frame"][8:]
                if f["render_steps"]
            ]
            ids = [f["frame"] for f in frames]
            if matched is None:
                matched = ids
            assert ids == matched and len(ids) == view["frames"]
            view["below_300k"] = sum(f["steps"] < 300000 for f in frames)
            view["p90_steps"] = sorted(f["steps"] for f in frames)[
                (9 * len(ids) - 1) // 10
            ]
            print(
                n,
                key,
                view["median_steps"],
                view["below_300k"],
                round(view["median_host_fps"], 2),
                [round(x, 2) for x in view["host_fps"]],
                round(view["imiss"] / len(ids)),
                round((view["dmiss_rd"] + view["dmiss_wr"]) / len(ids)),
            )
        route["fps_pass"] = (
            runs["next"]["complete_3d"]["median_host_fps"]
            >= runs["compact"]["complete_3d"]["median_host_fps"]
        )
        route["instruction_pass"] = runs["next"]["complete_3d"]["median_steps"] < 300000
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    if not all(r["fps_pass"] for r in result["doom"].values()):
        raise SystemExit(
            "FPS regression on at least one route, keep the previous build"
        )


if __name__ == "__main__":
    record(*map(Path, sys.argv[1:]))
