"""Reconcile both repetitions with the frozen Swift frame and view oracles."""

from pathlib import Path
import json
import platform
import re
import statistics
import subprocess
import sys

from experiments.views.record import audit, measure, objects, read, sha

VARIANTS = ("plain", "o2", "o3", "general", "jt", "swift", "hybrid")


def analyze(out, v, n, ref, count=2):
    run, numbers, model = audit(out, v, n, ref, [], count, v)
    assert model == ref["cache_model"]
    if "complete_3d" not in run:
        # The older view audit collected only window totals for the short
        # validation scripts. Use the same selection on newly timed replays.
        trials = [read(out / f"{v}.{n}.{i}.json") for i in range(1, count + 1)]
        numbers, measurements = measure(trials)
        run.update(measurements)
    if v in ("o2", "swift"):
        old = ref["doom"][str(n)]["runs"]["gcc30" if v == "o2" else v]
        for field in ("image_sha256", "text_sha256", "window"):
            assert old[field] == run[field], (v, field)
    link = (out / f"{v}.{n}.1.json.elf.map").read_text()
    for name in ("text", "data", "bss"):
        [(addr, size)] = re.findall(rf"^\.{name}\s+(0x\w+)\s+(0x\w+)$", link, re.M)
        run[name + "_bytes"] = int(size, 16)
    assert run.pop("executable_bytes") == run["text_bytes"]
    run["linked_bytes"] = int(addr, 16) + int(size, 16) - 0x100000
    full = run["complete_3d"]
    window = []
    first = {}
    for i in range(1, count + 1):
        data = read(out / f"{v}.{n}.{i}.json")
        frames = data["per_frame"][8:]
        assert [f["frame"] for f in frames if f["render_steps"]] == numbers
        window.append(len(frames) * 1e9 / sum(f["frame_ns"] for f in frames))
        for key in ("guest_heap", "max_frame_pointer"):
            assert data[key] == run.setdefault(key, data[key])
        for key in ("imiss", "dmiss_rd", "dmiss_wr"):
            values = [f[key] for f in frames]
            assert min(values) >= 0 and values == first.setdefault(key, values)
            assert sum(values) == run["window"][key]
            full[key] = sum(data["per_frame"][j - 1][key] for j in numbers)
    run["window_host_fps"] = window
    run["median_window_host_fps"] = statistics.median(window)
    return run


def record(out):
    prior = Path("results/swift.json")
    ref = read(prior)
    report = {
        k: ref[k] for k in ("profiler_sha256", "wad_sha256", "cache_model", "warm")
    }
    report.update(
        prior_sha256=sha(prior),
        host=platform.machine(),
        pypy=subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        direct=read(out / "direct.json"),
        doom={},
    )
    expected = objects(out.parent / "six/gcc30.map")
    for v in VARIANTS:
        if v == "swift":
            continue
        paths = objects(out / (v + ".map"))
        assert len(paths) == len(expected) == 30
        assert [Path(x).name.split(".")[0] for x in paths] == [
            Path(x).name.split(".")[0] for x in expected
        ]
    for n in ("640", "2000"):
        old = ref["doom"][n]
        route = report["doom"][n] = {
            k: old[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        route["runs"] = {}
        for v in VARIANTS:
            run = route["runs"][v] = analyze(out, v, int(n), ref)
            s = run["complete_3d"]
            print(
                n,
                v,
                run["text_bytes"],
                s["median_steps"],
                round(s["steps_per_frame"]),
                round(s["median_host_fps"], 2),
                *(round(s[k] / s["frames"]) for k in ("imiss", "dmiss_rd", "dmiss_wr")),
            )
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
