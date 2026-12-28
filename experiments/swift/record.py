"""Verify the complete-frame study against the previous complete-frame receipt."""

import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from experiments.swift.lower import generate
from experiments.swift.wall import TEXELS, LIT
from experiments.fast.flats import LIMIT, PAGES
from experiments.views.record import audit, objects, read, sha, timed

variants = ("swift", "slim", "gcc30")


def check_link(out):
    changed = generate(out.parent)
    hashes = {}
    for name, code in changed.items():
        path = out / f"{name}.swift.s"
        assert path.read_text() == code
        hashes[name] = sha(path)
    expected = []
    for path in objects(out.parent / "slim/slim.map"):
        name = Path(path).name.split(".")[0]
        expected.append(f"../swift/{name}.swift.o" if name in changed else path)
    assert len(expected) == 30
    assert sum(p.endswith(".swift.o") for p in expected) == len(changed)
    assert objects(out / "swift.map") == expected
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
        row, numbers, cache = audit(out, v, n, ref, list(assembly), count, "swift")
        assert cache == ref["cache_model"]
        link = (out / f"{v}.{n}.1.json.elf.map").read_text()
        # Count actual placement, including the padding between sections.
        sections = {}
        for name in ("text", "data", "bss"):
            ((address, size),) = re.findall(
                rf"^\.{name}\s+(0x\w+)\s+(0x\w+)$", link, re.M
            )
            sections[name] = (int(address, 16), int(size, 16))
        assert sections["text"] == (0x100000, row["executable_bytes"])
        row["data_bytes"] = sections["data"][1]
        row["bss_bytes"] = sections["bss"][1]
        row["linked_bytes"] = sum(sections["bss"]) - sections["text"][0]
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
            assert total == prior["runs"]["slim"]["background_hits_including_warmup"]
            row["background_hits_including_warmup"] = total
        stats = row["complete_3d"]
        frames = read(out / f"{v}.{n}.1.json")["per_frame"]
        # Include the game, HUD, copy and presentation work outside the
        # renderer. Verify each counter against the entire post-warmup run.
        for trial in range(1, count + 1):
            data = read(out / f"{v}.{n}.{trial}.json")
            for field in ("guest_heap", "max_frame_pointer"):
                assert data[field] == row.setdefault(field, data[field])
            for key in ("imiss", "dmiss_rd", "dmiss_wr"):
                samples = [f[key] for f in data["per_frame"][8:]]
                assert min(samples) >= 0 and sum(samples) == data["window"][key]
                assert samples == [f[key] for f in frames[8:]]
                stats[key] = sum(frames[i - 1][key] for i in numbers)
        steps[v] = [frames[i - 1]["steps"] for i in numbers]
        stats["steps_by_view"] = steps[v]
        stats["below_325k"] = sum(x < 325000 for x in steps[v])
        stats["p90_steps"] = sorted(steps[v])[(9 * len(numbers) - 1) // 10]
        if v == "swift":
            state = {
                (
                    t["_ir_flat_count"],
                    t["_ir_shade_count"],
                    t["_ir_lit_count"],
                    t["_ir_tex_count"],
                )
                for i in range(1, count + 1)
                for t in (read(out / f"{v}.{n}.{i}.json")["peek"],)
            }
            ((flat, lit, columns, slots),) = state
            assert 0 < columns <= LIT and 0 < slots <= TEXELS
            assert 0 < flat <= LIMIT and 0 < lit <= PAGES
            row.update(
                flat_count=flat,
                shaded_pages=lit,
                lit_columns=columns,
                texture_slots=slots,
            )
        else:
            assert steps[v] == prior["runs"][v]["complete_3d"]["steps_by_view"]
            for key in (
                "median_steps",
                "below_400k",
                "peak_steps",
                "imiss",
                "dmiss_rd",
                "dmiss_wr",
            ):
                assert stats[key] == prior["runs"][v]["complete_3d"][key]
        print(
            n,
            v,
            stats["median_steps"],
            stats["below_325k"],
            round(stats["median_host_fps"], 2),
            "complete 3D FPS",
        )
    if n in timed:
        pairs = list(zip(steps["swift"], steps["slim"]))
        route["changes_vs_previous"] = dict(
            threshold=325000,
            crossed_below=sum(a < 325000 <= b for a, b in pairs),
            crossed_back=sum(b < 325000 <= a for a, b in pairs),
            improved=sum(a < b for a, b in pairs),
            tied=sum(a == b for a, b in pairs),
            worse=sum(a > b for a, b in pairs),
        )
    return route


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/slim.json")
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
    src.update(str(p) for p in Path("experiments/swift").iterdir() if p.is_file())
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
        assert all(report[suite][v] == ref[suite]["slim"] for v in variants)
    assert report["direct"]["cases_per_compiler"] == ref["direct"]["cases_per_compiler"]
    for key, count in ref["cache_checks"].items():
        assert report["cache_checks"][key] == count
    for n, key in keys.items():
        assert sha(key) == ref["doom"][str(n)]["keys_sha256"]
        report["doom"][str(n)] = analyze(out, n, ref, report["assembly_sha256"])
    (out / "swift.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
