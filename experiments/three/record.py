"""Record timed and untimed three-function experiments after replay verification."""

import hashlib
import json
import os
import platform
import statistics
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"
prior = json.loads(Path("results/tune.json").read_text())
targets = ("AM_clipMline", "R_DrawSpanLow", "R_MapPlane")
batch = (out / "targets").read_text().splitlines()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def code_size(path):
    data = path.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    stride, count = struct.unpack_from("<HH", data, 46)
    sections = [
        struct.unpack_from("<10I", data, start + i * stride) for i in range(count)
    ]
    return sum(s[5] for s in sections if s[2] & 4)


def sample(v, n):
    timed = n in (640, 2000) and v != "tuned"
    paths = [out / f"{v}.{n}.{i + 1}.json" for i in range(3 if timed else 1)]
    runs = [json.loads(path.read_text()) for path in paths]
    a = runs[0]
    for b in runs:
        assert all(
            b[k] == a[k] for k in ("window", "per_frame", "functions", "image_sha256")
        )
        assert sum(f["insns"] for f in b["functions"]) == b["window"]["steps"]
        assert b["frames"] == n and b["warm"] == 8 and b["elapsed_ns"] > 0
    elapsed = [b["elapsed_ns"] for b in runs] if timed else []
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    elf = Path(str(paths[0]) + ".elf")
    lines = Path(str(elf) + ".map").read_text().splitlines()

    def address(name):
        (addr,) = [int(s.split()[0], 16) for s in lines if s.endswith(" _" + name)]
        return addr

    # The span pass requires distinct aligned scalar globals.
    coords = {address(k) for k in ("ds_x1", "ds_x2", "ds_y")}
    assert len(coords) == 3 and all(x % 4 == 0 for x in coords)
    functions = {}
    rest = Counter()
    selected = {"_" + t for t in targets}
    for f in a["functions"]:
        if f["name"] not in selected:
            rest[f["name"]] += f["insns"]
    for name in batch:
        addr = address(name)
        assert addr >= 0x100000 + 376096
        matches = [f for f in a["functions"] if f["name"] == "_" + name]
        assert len(matches) <= 1
        f = matches[0] if matches else {}
        row = dict(entries=f.get("entries", 0), instructions=f.get("insns", 0))
        if name in targets:
            row.update(
                address=hex(addr),
                **{k: f[k] for k in ("size", "loads", "stores", "branches") if k in f},
            )
        functions[name] = row
    result = dict(
        image_sha256=a["image_sha256"],
        elf_sha256=digest(elf),
        executable_bytes=code_size(elf),
        window={
            k: a["window"][k]
            for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
        },
        steps_per_frame=a["per_frame_window"]["steps"],
        functions=functions,
        elapsed_ns=elapsed,
        host_fps=fps,
        median_host_fps=statistics.median(fps) if fps else None,
    )
    return result, rest


def workload(n, key):
    rows = {}
    other = {}
    variants = ["gcc20", "seven", "final"]
    if n in (640, 2000):
        variants.append("tuned")
    for v in variants:
        rows[v], other[v] = sample(v, n)
    for name in batch:
        assert len({r["functions"][name]["entries"] for r in rows.values()}) == 1
        if n != 168:
            assert rows["final"]["functions"][name]["entries"] > 0
    for name in targets:
        assert (
            rows["seven"]["functions"][name]["instructions"]
            == rows["gcc20"]["functions"][name]["instructions"]
        )

    def remaining(row):
        return row["window"]["steps"] - sum(
            row["functions"][k]["instructions"] for k in targets
        )

    for v in ("seven", "tuned"):
        if v in rows:
            assert other[v] == other["final"], (n, v)
            assert remaining(rows[v]) == remaining(rows["final"])
    if n == 640:
        control = json.loads((out / "control.640.1.json").read_text())
        hashes = hashlib.sha256(
            "".join(f["hash"] for f in control["per_frame"]).encode()
        ).hexdigest()
    else:
        stored = prior["doom"][str(n)]
        assert digest(key) == stored["keys_sha256"]
        hashes = stored["hashes_sha256"]
    for v in variants:
        run = json.loads((out / f"{v}.{n}.1.json").read_text())
        assert (
            hashlib.sha256(
                "".join(f["hash"] for f in run["per_frame"]).encode()
            ).hexdigest()
            == hashes
        )
    return dict(
        frames_matched=n, keys_sha256=digest(key), hashes_sha256=hashes, runs=rows
    )


report = {
    k: prior[k]
    for k in ("ftlc", "gcc", "profiler_sha256", "preprocessed_sha256", "wad_sha256")
}
for name, expected in report["profiler_sha256"].items():
    assert digest(tools / name) == expected, name
for name, expected in report["preprocessed_sha256"].items():
    assert digest(out / (name + ".c")) == expected, name
sources = set(prior["source_sha256"])
sources.update(str(p) for p in Path("experiments/three").iterdir() if p.is_file())
keys = {
    168: tools / "keys.txt",
    512: Path("experiments/tune/route.txt"),
    640: Path("experiments/three/route.txt"),
    2000: tools / "keys3.txt",
}
report.update(
    i960=subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
    host=platform.platform(),
    pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
    source_sha256={p: digest(Path(p)) for p in sorted(sources)},
    warm=8,
    control_sha256=digest(out / "control.o"),
    variants={
        "gcc20": "GCC for all twenty",
        "seven": "GCC for these three, IR960 for the other seventeen",
        "tuned": "Previous IR960 twenty",
        "final": "New IR960 twenty",
    },
    direct=json.loads((out / "direct-three.json").read_text()),
    doom={str(n): workload(n, key) for n, key in keys.items()},
)
(out / "three.json").write_text(json.dumps(report, indent=2) + "\n")
