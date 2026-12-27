"""Audit matched replays and save the complete ranking and trial results."""

import hashlib
import json
import os
import platform
import statistics
import struct
import subprocess
import sys
from pathlib import Path

from prepare import units

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"
previous = json.loads(Path("results/three.json").read_text())
names = list(units.values())
helper = "doom_nl_abs"
four = sys.argv[2:] == ["--four"]
assert four or sys.argv[2:] in ([], ["--next"])
if four:
    from experiments.four.lower import targets

    study, group = "four", "four"
    selected = list(targets)
    matched, candidate = "fourcc", "opt"
    prior = json.loads(Path("results/next.json").read_text())
else:
    study, group = "next", "ten"
    selected = names
    matched, candidate = "matched", "ir30"
variants = {
    "gcc30": "GCC for all thirty",
    matched: "GCC for these four, IR960 for the other 26"
    if four
    else "GCC for these ten, IR960 for the earlier twenty",
    candidate: "IR960 for all thirty",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_elf(path, v):
    """Check all strong definitions and the actual thinker address installed at spawn."""
    lines = Path(str(path) + ".map").read_text().splitlines()
    addresses = {}
    base = "gcc20" if v == "gcc30" else "final"
    limit = 0x100000 + previous["doom"]["2000"]["runs"][base]["executable_bytes"]
    for name in names:
        (addr,) = [
            int(line.split()[0], 16) for line in lines if line.endswith(" _" + name)
        ]
        assert addr >= limit, (v, name, hex(addr))
        addresses[name] = addr
    data = path.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    stride, count = struct.unpack_from("<HH", data, 46)
    sections = [
        struct.unpack_from("<10I", data, start + i * stride) for i in range(count)
    ]
    code = [s for s in sections if s[2] & 4]
    (text,) = [s for s in code if s[3] == 0x100000]
    (ptr,) = struct.unpack_from("<I", data, text[4] + 0x22358)
    assert ptr == addresses["P_MobjThinker"]
    return addresses, sum(s[5] for s in code)


def sample(v, n):
    trials = {2000: 6 if four else 3, 640: 6}.get(n, 1)
    paths = [out / f"{v}.{n}.{i + 1}.json" for i in range(trials)]
    runs = [json.loads(path.read_text()) for path in paths]
    a = runs[0]
    for b in runs:
        assert all(
            b[k] == a[k] for k in ("window", "per_frame", "functions", "image_sha256")
        )
        assert sum(f["insns"] for f in b["functions"]) == b["window"]["steps"]
        assert b["frames"] == n and b["warm"] == 8 and b["elapsed_ns"] > 0
        assert b["wad_sha256"] == previous["wad_sha256"]
    expected = previous["doom"][str(n)]["hashes_sha256"]
    assert (
        hashlib.sha256("".join(f["hash"] for f in a["per_frame"]).encode()).hexdigest()
        == expected
    )
    elf = Path(str(paths[0]) + ".elf")
    addresses, size = inspect_elf(elf, v)
    elapsed = [b["elapsed_ns"] for b in runs] if trials > 1 else []
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    functions = {}
    for name in names + [helper]:
        (f,) = [f for f in a["functions"] if f["name"] == "_" + name]
        assert f["entries"] > 0
        functions[name] = dict(
            entries=f["entries"],
            instructions=f["insns"],
            **{k: f[k] for k in ("size", "loads", "stores", "branches")},
        )
        if name in addresses:
            functions[name]["address"] = hex(addresses[name])
    rest = sorted(
        (f["name"], f["entries"], f["insns"])
        for f in a["functions"]
        if f["name"].removeprefix("_") not in selected + [helper]
    )
    result = dict(
        image_sha256=a["image_sha256"],
        elf_sha256=digest(elf),
        executable_bytes=size,
        window={
            k: a["window"][k]
            for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
        },
        steps_per_frame=a["per_frame_window"]["steps"],
        functions=functions,
        ten_instructions=sum(functions[k]["instructions"] for k in names),
        elapsed_ns=elapsed,
        host_fps=fps,
        median_host_fps=statistics.median(fps) if fps else None,
    )
    if four:
        result["four_instructions"] = sum(
            functions[k]["instructions"] for k in selected
        )
    return result, rest


def audit_four(n, rows):
    """Match the prior rebuild and isolate every change to the four bodies."""
    gcc, ir = rows[matched], rows[candidate]
    old = prior["doom"][str(n)]["runs"]
    for key in ("image_sha256", "elf_sha256", "window", "functions"):
        assert rows["gcc30"][key] == old["gcc30"][key], (n, key)
    for name in names:
        baseline = "matched" if name in selected else "ir30"
        for key in ("entries", "instructions", "loads", "stores", "branches"):
            assert (
                gcc["functions"][name][key] == old[baseline]["functions"][name][key]
            ), (n, name, key)
    if n in (640, 2000):
        for name in names:
            assert (
                ir["functions"][name]["instructions"]
                < rows["gcc30"]["functions"][name]["instructions"]
            ), (n, name)
    changed = sum(
        old["ir30"]["functions"][k]["instructions"] - ir["functions"][k]["instructions"]
        for k in selected
    )
    assert old["ir30"]["window"]["steps"] - ir["window"]["steps"] == changed


def workload(n, key):
    rows = {}
    other = {}
    for v in variants:
        rows[v], other[v] = sample(v, n)
    for name in names:
        assert len({r["functions"][name]["entries"] for r in rows.values()}) == 1, (
            n,
            name,
        )
    assert other[matched] == other[candidate], n
    gcc, ir = rows[matched], rows[candidate]
    cost = group + "_instructions"
    saving = gcc[cost] - ir[cost]
    if four:
        audit_four(n, rows)
    # GCC calls abs in R_StoreWallRange and R_DrawPlanes. FTLC expands
    # those inside the target bodies. Account for the callee separately.
    abs_saving = (
        gcc["functions"][helper]["instructions"]
        - ir["functions"][helper]["instructions"]
    )
    assert saving + abs_saving == gcc["window"]["steps"] - ir["window"]["steps"]
    ref = previous["doom"][str(n)]
    assert digest(key) == ref["keys_sha256"]
    return dict(
        frames_matched=n,
        keys_sha256=digest(key),
        hashes_sha256=ref["hashes_sha256"],
        matched_savings={
            group: saving,
            "abs_callee": abs_saving,
            "total": saving + abs_saving,
        },
        runs=rows,
    )


report = {k: previous[k] for k in ("ftlc", "gcc", "profiler_sha256", "wad_sha256")}
for name, expected in report["profiler_sha256"].items():
    assert digest(tools / name) == expected, name
sources = set(previous["source_sha256"])
sources.update(str(p) for p in Path("experiments/next").iterdir() if p.is_file())
if four:
    sources.update(str(p) for p in Path("experiments/four").iterdir() if p.is_file())
    for v in ("gcc30", "ir30", "matched"):
        assert (
            digest(out / (v + ".o")) == prior["doom"]["2000"]["runs"][v]["image_sha256"]
        )
keys = {
    168: tools / "keys.txt",
    512: Path("experiments/tune/route.txt"),
    640: Path("experiments/three/route.txt"),
    2000: tools / "keys3.txt",
}
ranking = json.loads((out / "ranking.json").read_text())
report.update(
    i960=subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
    host=platform.platform(),
    pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
    source_sha256={p: digest(Path(p)) for p in sorted(sources)},
    warm=8,
    preprocessed_sha256={u: digest(out / (u + ".c")) for u in units},
    baseline_sha256={
        v: digest(out / (v + ".o")) for v in ("control", "final", "gcc20")
    },
    variants=variants,
    direct=json.loads((out / f"direct-{study}.json").read_text()),
    selected=selected,
    excluded_platform=["doom_nl_DG_DrawFrame"],
    profiled_frames=[168, 2000],
    doom={str(n): workload(n, key) for n, key in keys.items()},
)
if four:
    assert report["preprocessed_sha256"] == prior["preprocessed_sha256"]
    assert report["baseline_sha256"] == prior["baseline_sha256"]
    assert ranking == prior["ranking"]
    report["next_sha256"] = digest(Path("results/next.json"))
    report["assembly_sha256"] = {
        name: {v: digest(out / f"{name}.{v}.s") for v in ("gcc", "ir", "four")}
        for name in selected
    }
else:
    report["ranking"] = ranking
(out / f"{study}.json").write_text(json.dumps(report, indent=2) + "\n")
