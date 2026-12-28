"""Verify the complete-frame study against the previous view-by-view receipt."""

import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from experiments.frames.lower import generate
from experiments.views.record import audit, objects, read, sha, timed

variants = ("frames", "views", "gcc30")


def check_link(out, variant):
    reuse = variant == "frames"
    changed = generate(out.parent, reuse)
    suffix = "frame" if reuse else "loops"
    hashes = {}
    for name, code in changed.items():
        path = out / f"{name}.{suffix}.s"
        assert path.read_text() == code
        hashes[name] = sha(path)
    expected = []
    for path in objects(out.parent / "views/views.map"):
        name = Path(path).name.split(".")[0]
        expected.append(f"../frames/{name}.{suffix}.o" if name in changed else path)
    assert len(expected) == 30
    assert sum(p.endswith(f".{suffix}.o") for p in expected) == len(changed)
    assert objects(out / f"{variant}.map") == expected
    return hashes


def analyze(out, n, ref, assembly, trials=6):
    prior = ref["doom"][str(n)]
    route = {
        key: prior[key] for key in ("keys_sha256", "hashes_sha256", "frames_matched")
    }
    runs = route["runs"] = {}
    for v in variants + (("loops",) if n in timed else ()):
        count = trials if n in timed and v != "loops" else 1
        names = list(assembly["loops" if v == "loops" else "frames"])
        row, numbers, cache = audit(
            out, v, n, ref, names, count, "loops" if v == "loops" else "frames"
        )
        assert cache == ref["cache_model"]
        link = (out / f"{v}.{n}.1.json.elf.map").read_text()
        (size,) = re.findall(r"^\.bss\s+0x\w+\s+(0x\w+)$", link, re.M)
        row["bss_bytes"] = int(size, 16)
        runs[v] = row
        if n not in timed:
            continue
        assert numbers == route.setdefault("view_frames", numbers)
        if v == "frames":
            hits = {
                read(out / f"{v}.{n}.{i}.json")["peek"]["_ir_hits"]
                for i in range(1, count + 1)
            }
            (total,) = hits
            assert 0 < total <= len(numbers) + ref["warm"]
            row["background_hits_including_warmup"] = total
        if v == "loops":
            # A single diagnostic pass can attribute instructions only.
            for scope in ("renderer", "complete_3d"):
                for key in ("host_fps", "median_host_fps", "elapsed_ns"):
                    del row[scope][key]
        print(
            n,
            v,
            [
                (
                    k,
                    round(row[k]["steps_per_frame"], 2),
                    round(row[k]["median_host_fps"], 2)
                    if v != "loops"
                    else "profile only",
                )
                for k in ("complete_3d", "renderer")
            ],
        )
    return route


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/views.json")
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
    src.update(str(p) for p in Path("experiments/frames").iterdir() if p.is_file())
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
        assembly_sha256={v: check_link(out, v) for v in ("frames", "loops")},
        direct=read(out / "direct.json"),
        renderer_checks=read(out / "renderer.json"),
        additional_checks=read(out / "extra.json"),
        cache_checks=read(out / "cache.json"),
        doom={},
    )
    for suite in ("renderer_checks", "additional_checks"):
        assert all(report[suite][v] == ref[suite]["views"] for v in variants)
    assert report["direct"]["cases_per_compiler"] == ref["direct"]["cases_per_compiler"]
    for n, key in keys.items():
        assert sha(key) == ref["doom"][str(n)]["keys_sha256"]
        report["doom"][str(n)] = analyze(out, n, ref, report["assembly_sha256"])
    (out / "frames.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    if "--audit-only" not in sys.argv:
        subprocess.run(["bash", "experiments/frames/loops.sh", out], check=True)
    record(out)
