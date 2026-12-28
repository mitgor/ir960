"""Verify the complete-frame study against the previous complete-frame receipt."""

import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from experiments.fast.lower import generate
from experiments.fast.flats import LIMIT, PAGES
from experiments.views.record import audit, objects, read, sha, timed

variants = ("fast", "median", "gcc30")


def check_link(out):
    changed = generate(out.parent)
    hashes = {}
    for name, code in changed.items():
        path = out / f"{name}.fast.s"
        assert path.read_text() == code
        hashes[name] = sha(path)
    expected = []
    for path in objects(out.parent / "median/median.map"):
        name = Path(path).name.split(".")[0]
        expected.append(f"../fast/{name}.fast.o" if name in changed else path)
    assert len(expected) == 30
    assert sum(p.endswith(".fast.o") for p in expected) == len(changed)
    assert objects(out / "fast.map") == expected
    return hashes


def analyze(out, n, ref, assembly, trials=6):
    prior = ref["doom"][str(n)]
    route = {
        key: prior[key] for key in ("keys_sha256", "hashes_sha256", "frames_matched")
    }
    runs = route["runs"] = {}
    steps = {}
    count = trials if n in timed else 1
    for v in variants:
        row, numbers, cache = audit(out, v, n, ref, list(assembly), count, "fast")
        assert cache == ref["cache_model"]
        link = (out / f"{v}.{n}.1.json.elf.map").read_text()
        (size,) = re.findall(r"^\.bss\s+0x\w+\s+(0x\w+)$", link, re.M)
        row["bss_bytes"] = int(size, 16)
        runs[v] = row
        if n not in timed:
            continue
        assert numbers == route.setdefault("view_frames", numbers)
        if v != "gcc30":
            hits = {
                read(out / f"{v}.{n}.{i}.json")["peek"]["_ir_hits"]
                for i in range(1, count + 1)
            }
            (total,) = hits
            assert total == prior["runs"]["median"]["background_hits_including_warmup"]
            row["background_hits_including_warmup"] = total
        stats = row["complete_3d"]
        frames = read(out / f"{v}.{n}.1.json")["per_frame"]
        steps[v] = [frames[i - 1]["steps"] for i in numbers]
        stats["steps_by_view"] = steps[v]
        stats["below_375k"] = sum(x < 375000 for x in steps[v])
        stats["p90_steps"] = sorted(steps[v])[(9 * len(numbers) - 1) // 10]
        if v == "fast":
            state = {
                (t["_ir_flat_count"], t["_ir_shade_count"])
                for i in range(1, count + 1)
                for t in (read(out / f"{v}.{n}.{i}.json")["peek"],)
            }
            ((flat, lit),) = state
            assert 0 < flat <= LIMIT and 0 < lit <= PAGES
            row.update(flat_count=flat, shaded_pages=lit)
        else:
            assert steps[v] == prior["runs"][v]["complete_3d"]["steps_by_view"]
            for key in ("median_steps", "below_400k", "peak_steps"):
                assert stats[key] == prior["runs"][v]["complete_3d"][key]
        print(
            n,
            v,
            stats["median_steps"],
            stats["below_375k"],
            round(stats["median_host_fps"], 2),
            "complete 3D FPS",
        )
    if n in timed:
        pairs = list(zip(steps["fast"], steps["median"]))
        route["changes_vs_previous"] = dict(
            threshold=375000,
            crossed_below=sum(a < 375000 <= b for a, b in pairs),
            crossed_back=sum(b < 375000 <= a for a, b in pairs),
            improved=sum(a < b for a, b in pairs),
            tied=sum(a == b for a, b in pairs),
            worse=sum(a > b for a, b in pairs),
        )
    return route


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/median.json")
    ref = read(prior)
    for name, expected in ref["profiler_sha256"].items():
        assert sha(tools / name) == expected
    assert read(out.parent / "inputs.json") == ref["inputs"]
    keys = {
        168: tools / "keys.txt",
        512: Path("experiments/tune/route.txt"),
        640: Path("experiments/three/route.txt"),
        2000: tools / "keys3.txt",
    }
    src = set(ref["source_sha256"])
    src.update(str(p) for p in Path("experiments/fast").iterdir() if p.is_file())
    report = {
        k: ref[k]
        for k in (
            "ftlc",
            "gcc",
            "profiler_sha256",
            "wad_sha256",
            "warm",
            "inputs",
            "cache_model",
        )
    }
    report.update(
        prior_sha256=sha(prior),
        i960=subprocess.check_output(
            ["git", "-C", root, "rev-parse", "HEAD"], text=True
        ).strip(),
        host=platform.platform(),
        pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
        source_sha256={s: sha(Path(s)) for s in sorted(src)},
        assembly_sha256=check_link(out),
        direct=read(out / "direct.json"),
        renderer_checks=read(out / "renderer.json"),
        additional_checks=read(out / "extra.json"),
        cache_checks=read(out / "cache.json"),
        doom={},
    )
    for suite in ("renderer_checks", "additional_checks"):
        assert all(report[suite][v] == ref[suite]["median"] for v in variants)
    assert report["direct"]["cases_per_compiler"] == ref["direct"]["cases_per_compiler"]
    for key, count in ref["cache_checks"].items():
        assert report["cache_checks"][key] == count
    for n, key in keys.items():
        assert sha(key) == ref["doom"][str(n)]["keys_sha256"]
        report["doom"][str(n)] = analyze(out, n, ref, report["assembly_sha256"])
    (out / "fast.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
