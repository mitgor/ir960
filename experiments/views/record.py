"""Audit the guest images, frame sequences, instruction counts and host timers."""

import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
from pathlib import Path

from experiments.six.record import inspect, sha
from experiments.views.lower import generate

variants = ("views", "pairs", "gcc30")
timed = (2000, 640)
phases = ("bsp_walls", "planes", "masked")


def read(path):
    return json.loads(path.read_text())


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def samples(trials, steps, clock):
    """Use total elapsed time per trial. Individual frame rates are not additive."""
    counts = [f[steps] for f in trials[0]]
    times = [sum(f[clock] for f in frames) for frames in trials]
    fps = [len(counts) * 1e9 / ns for ns in times]
    return dict(
        frames=len(counts),
        steps=sum(counts),
        steps_per_frame=statistics.mean(counts),
        median_steps=statistics.median(counts),
        peak_steps=max(counts),
        below_400k=sum(x < 400000 for x in counts),
        elapsed_ns=times,
        host_fps=fps,
        median_host_fps=statistics.median(fps),
    )


def measure(trials):
    selected = []
    for trial in trials:
        frames = trial["per_frame"][trial["warm"] :]
        for f in frames:
            assert 0 <= f["render_ns"] <= f["frame_ns"] and f["frame_ns"] > 0
            assert 0 <= f["render_steps"] <= f["steps"]
            assert bool(f["render_steps"]) == bool(f["render_ns"])
        views = [f for f in frames if f["render_steps"]]
        selected.append(views)
        assert [f["render_steps"] for f in frames] == [
            f["render_steps"] for f in trials[0]["per_frame"][trial["warm"] :]
        ]
    numbers = [f["frame"] for f in selected[0]]
    renderer = samples(selected, "render_steps", "render_ns")
    full = samples(selected, "steps", "frame_ns")
    phases_per_frame = trials[0]["phases_per_frame"]
    phase_counts = {
        k: round(phases_per_frame[k]["steps"] * len(frames)) for k in phases
    }
    assert sum(phase_counts.values()) == renderer["steps"]
    renderer["phase_steps"] = phase_counts
    renderer["imiss"] = round(
        sum(phases_per_frame[k]["imiss"] for k in phases) * len(frames)
    )
    renderer["dmiss_rd"] = round(
        sum(phases_per_frame[k]["miss"] for k in phases) * len(frames)
    )
    return numbers, dict(renderer=renderer, complete_3d=full)


def audit(out, variant, n, ref, names, count, candidate="views"):
    prior = ref["doom"][str(n)]
    obj = sha(out / (variant + ".o"))
    elf = out / f"{variant}.{n}.1.json.elf"
    binary = sha(elf)
    trials = []
    for i in range(1, count + 1):
        path = out / f"{variant}.{n}.{i}.json"
        data = read(path)
        assert sha(Path(str(path) + ".elf")) == binary
        assert data["image_sha256"] == obj and data["wad_sha256"] == ref["wad_sha256"]
        assert data["status"] == "stopped at frame limit"
        assert data["frames"] == len(data["per_frame"]) == n and data["warm"] == 8
        frames = data["per_frame"]
        assert [f["frame"] for f in frames] == list(range(1, n + 1))
        assert digest("".join(f["hash"] for f in frames)) == prior["hashes_sha256"]
        assert sum(f["steps"] for f in frames[8:]) == data["window"]["steps"]
        assert data["cache_model"]["enabled"]
        if trials:
            for field in ("cache_model", "window", "phases_per_frame"):
                assert data[field] == trials[0][field]
            assert [f["steps"] for f in frames] == [
                f["steps"] for f in trials[0]["per_frame"]
            ]
        trials.append(data)
    run = dict(
        image_sha256=obj,
        elf_sha256=binary,
        **inspect(elf, variant, names),
        window=data["window"],
        steps_per_frame=data["window"]["steps"] / (n - 8),
    )
    if variant != candidate:
        old = prior["runs"][variant]
        for field in ("image_sha256", "elf_sha256", "text_sha256"):
            assert run[field] == old[field], (variant, n, field)
        assert all(run["window"][k] == x for k, x in old["window"].items())
    numbers = []
    if n in timed:
        numbers, result = measure(trials)
        run.update(result)
        if "view_frames" in prior:
            assert numbers == prior["view_frames"]
            if variant != candidate:
                for scope in ("complete_3d", "renderer"):
                    assert run[scope]["steps"] == old[scope]["steps"]
        else:
            coverage = prior["coverage"]["view"]
            assert len(numbers) == coverage["frames"]
            if variant != candidate:
                assert run["complete_3d"]["steps"] == coverage[variant]
    return run, numbers, data["cache_model"]


def objects(path):
    return [
        line.split()[1]
        for line in path.read_text().splitlines()
        if line.startswith("LOAD ")
    ]


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/pairs.json")
    ref = read(prior)
    for name, expected in ref["profiler_sha256"].items():
        assert sha(tools / name) == expected
    assert read(out.parent / "inputs.json") == ref["inputs"]
    changed = generate(out.parent)
    for name, code in changed.items():
        assert (out / (name + ".view.s")).read_text() == code
    expected = []
    for path in objects(out.parent / "pairs/pairs.map"):
        name = Path(path).name.split(".")[0]
        expected.append(f"../views/{name}.view.o" if name in changed else path)
    assert len(expected) == 30 and sum(p.endswith(".view.o") for p in expected) == len(
        changed
    )
    assert objects(out / "views.map") == expected
    keys = {
        168: tools / "keys.txt",
        512: Path("experiments/tune/route.txt"),
        640: Path("experiments/three/route.txt"),
        2000: tools / "keys3.txt",
    }
    src = set(ref["source_sha256"])
    src.update(str(p) for p in Path("experiments/views").iterdir() if p.is_file())
    report = {
        k: ref[k]
        for k in ("ftlc", "gcc", "profiler_sha256", "wad_sha256", "warm", "inputs")
    }
    report.update(
        prior_sha256=sha(prior),
        i960=subprocess.check_output(
            ["git", "-C", root, "rev-parse", "HEAD"], text=True
        ).strip(),
        host=platform.platform(),
        pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
        source_sha256={s: sha(Path(s)) for s in sorted(src)},
        assembly_sha256={name: sha(out / (name + ".view.s")) for name in changed},
        direct=read(out / "direct.json"),
        renderer_checks=read(out / "renderer.json"),
        additional_checks=read(out / "extra.json"),
        doom={},
    )
    for suite in ("renderer_checks", "additional_checks"):
        assert all(report[suite][v] == report[suite]["pairs"] for v in variants)
    for n, key in keys.items():
        old = ref["doom"][str(n)]
        assert sha(key) == old["keys_sha256"]
        runs = {}
        route = dict(
            frames_matched=n,
            keys_sha256=sha(key),
            hashes_sha256=old["hashes_sha256"],
            runs=runs,
        )
        for v in variants:
            row, numbers, cache = audit(
                out, v, n, ref, list(changed), 6 if n in timed else 1
            )
            assert cache == report.setdefault("cache_model", cache)
            runs[v] = row
            if n in timed:
                assert numbers == route.setdefault("view_frames", numbers)
                print(
                    n,
                    v,
                    [
                        (
                            k,
                            round(row[k]["steps_per_frame"], 2),
                            round(row[k]["median_host_fps"], 2),
                        )
                        for k in ("renderer", "complete_3d")
                    ],
                )
        report["doom"][str(n)] = route
    (out / "views.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
