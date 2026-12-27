"""Audit the guest binaries, replay counters, timed intervals and attribution."""

import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import sys
from pathlib import Path

from experiments.pairs.lower import generate
from experiments.six.record import inspect, sha

variants = {
    "gcc30": "Optimized GCC for all 30 substitutions",
    "cross": "Previous IR960 (3348211)",
    "compiler": "IR960 with compiler changes only, untimed",
    "pairs": "IR960 with compiler changes and automap wall cache",
}
groups = {
    "columns": ["R_DrawColumnLow", "doom_column_c"],
    "spans": ["R_MapPlane", "R_DrawSpanLow", "doom_span"],
    "copy": ["doom_nl_memcpy"],
    "automap": ["AM_drawWalls", "AM_drawMline", "AM_clipMline", "AM_drawFline"],
}
names = [item for group in groups.values() for item in group]


def attribute(functions):
    # The profiler exposes several internal memcpy labels as separate
    # rows. Their visits are not additional calls. Include their entire
    # cost and retain only the public routine's entry count.
    fields = ("insns", "loads", "stores", "branches")
    selected = {k: dict(entries=0, **dict.fromkeys(fields, 0)) for k in names}
    other = []
    for f in functions:
        key = f["name"]
        if key.startswith("Ldoom_nl_memcpy_b_"):
            row = selected["doom_nl_memcpy"]
        elif key.removeprefix("_") in names:
            row = selected[key.removeprefix("_")]
            row["entries"] = f["entries"]
        else:
            other.append((key, f["entries"], f["insns"]))
            continue
        for field in fields:
            row[field] += f[field]
    return selected, sorted(other)


def sample(out, v, n, ref):
    count = 6 if n in (640, 2000) and v != "compiler" else 1
    old = ref["doom"][str(n)]
    paths = [out / f"{v}.{n}.{i}.json" for i in range(1, count + 1)]
    a = json.loads(paths[0].read_text())
    obj = sha(out / (v + ".o"))
    elf = Path(str(paths[0]) + ".elf")
    elf_hash = sha(elf)
    elapsed = []
    for path in paths:
        trial = json.loads(path.read_text())
        assert sha(Path(str(path) + ".elf")) == elf_hash
        assert trial["frames"] == len(trial["per_frame"]) == n and trial["warm"] == 8
        assert trial["image_sha256"] == obj and trial["wad_sha256"] == ref["wad_sha256"]
        assert trial["status"] == "stopped at frame limit" and trial["elapsed_ns"] > 0
        assert all(trial[k] == a[k] for k in ("window", "per_frame", "functions"))
        if count > 1:
            elapsed.append(trial["elapsed_ns"])
    hashes = "".join(f["hash"] for f in a["per_frame"])
    assert hashlib.sha256(hashes.encode()).hexdigest() == old["hashes_sha256"]
    steps = a["window"]["steps"]
    assert sum(f["steps"] for f in a["per_frame"][8:]) == steps
    assert sum(f["insns"] for f in a["functions"]) == steps
    selected, other = attribute(a["functions"])
    totals = {
        k: sum(selected[name]["insns"] for name in members)
        for k, members in groups.items()
    }
    assert sum(totals.values()) + sum(t[2] for t in other) == steps
    # AM_drawMline stays in the original v20 text. Its section-relative
    # jump is already rebound to the substituted AM_drawFline.
    metadata = inspect(elf, v, [name for name in names if name != "AM_drawMline"])
    link = Path(str(elf) + ".map").read_text()
    assert re.search(r"^\s*0x0*101720\s+_AM_drawMline$", link, re.M)
    (bss,) = re.findall(r"^\.bss\s+0x\w+\s+(0x\w+)$", link, re.M)
    if v in ("compiler", "pairs"):
        assert " LR_DrawSpanLow_b5_packed" in link
        assert selected["R_DrawSpanLow"]["entries"] == 0
        assert selected["R_DrawSpanLow"]["insns"] > 0
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    row = dict(
        image_sha256=obj,
        elf_sha256=elf_hash,
        **metadata,
        bss_bytes=int(bss, 16),
        window={
            k: a["window"][k]
            for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
        },
        steps_per_frame=steps / (n - 8),
        frames_below_200k=sum(f["steps"] < 200000 for f in a["per_frame"][8:]),
        peak_frame_steps=max(f["steps"] for f in a["per_frame"][8:]),
        functions=selected,
        groups=totals,
        elapsed_ns=elapsed,
        host_fps=fps,
        median_host_fps=statistics.median(fps) if fps else None,
    )
    if v in ("cross", "gcc30"):
        for field in ("image_sha256", "text_sha256", "window"):
            assert row[field] == old["runs"][v][field], (v, n, field)
    return row, other


def workload(out, n, key, ref):
    rows = {}
    other = {}
    old = ref["doom"][str(n)]
    assert sha(key) == old["keys_sha256"]
    for v in variants:
        rows[v], other[v] = sample(out, v, n, ref)
    for k in ("R_DrawColumnLow", "R_MapPlane", "doom_nl_memcpy", "AM_drawWalls"):
        assert len({r["functions"][k]["entries"] for r in rows.values()}) == 1, (n, k)
    assert other["cross"] == other["compiler"] == other["pairs"]
    assert rows["cross"]["groups"]["automap"] == rows["compiler"]["groups"]["automap"]
    for group in ("columns", "spans", "copy"):
        assert rows["compiler"]["groups"][group] == rows["pairs"]["groups"][group]
    savings = {
        k: rows["cross"]["groups"][k] - rows["pairs"]["groups"][k] for k in groups
    }
    assert (
        sum(savings.values())
        == rows["cross"]["window"]["steps"] - rows["pairs"]["window"]["steps"]
    )
    return dict(
        frames_matched=n,
        keys_sha256=sha(key),
        hashes_sha256=old["hashes_sha256"],
        savings_vs_cross=savings,
        runs=rows,
    )


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    prior = Path("results/cross.json")
    ref = json.loads(prior.read_text())
    for name, digest in ref["profiler_sha256"].items():
        assert sha(tools / name) == digest
    assert json.loads((out.parent / "inputs.json").read_text()) == ref["inputs"]
    keys = {
        168: tools / "keys.txt",
        512: Path("experiments/tune/route.txt"),
        640: Path("experiments/three/route.txt"),
        2000: tools / "keys3.txt",
    }
    src = set(ref["source_sha256"])
    src.update(str(p) for p in Path("experiments/pairs").iterdir() if p.is_file())
    changed = generate(out.parent)
    for name, asm in changed.items():
        assert (out / (name + ".pair.s")).read_text() == asm

    def objects(path):
        return [
            line.split()[1]
            for line in path.read_text().splitlines()
            if line.startswith("LOAD ")
        ]

    for variant in ("compiler", "pairs"):
        expected = []
        for path in objects(out.parent / "cross/cross.map"):
            name = Path(path).name.split(".")[0]
            if name in changed and (variant == "pairs" or not name.startswith("AM_")):
                path = f"../pairs/{name}.pair.o"
            expected.append(path)
        assert objects(out / (variant + ".map")) == expected
        assert sum(p.endswith(".pair.o") for p in expected) == (
            6 if variant == "pairs" else 4
        )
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
        assembly_sha256={k: sha(out / (k + ".pair.s")) for k in changed},
        groups=groups,
        variants=variants,
        direct=json.loads((out / "direct.json").read_text()),
        renderer=json.loads((out / "renderer.json").read_text()),
        doom={str(n): workload(out, n, key, ref) for n, key in keys.items()},
    )
    # Collect path coverage only after all timing samples are on disk.
    for n in (640, 2000):
        with (out / f"coverage.{n}.log").open("w") as log:
            subprocess.run(
                ["pypy3", "experiments/pairs/paths.py", out, str(n), keys[n]],
                stdout=log,
                check=True,
            )
        coverage = json.loads((out / f"coverage.{n}.json").read_text())
        route = report["doom"][str(n)]
        for v, row in route["runs"].items():
            assert (
                coverage["view"][v] + coverage["automap"][v] == row["window"]["steps"]
            )
        assert coverage["view"]["compiler"] == coverage["view"]["pairs"]
        assert (
            coverage["counter_visits"]["LR_DrawSpanLow_b5_packed"]
            == route["runs"]["pairs"]["functions"]["R_MapPlane"]["entries"]
        )
        route["coverage"] = coverage
    (out / "pairs.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
