"""Collect reproducible counts and separate host timing samples after verify.py."""

import hashlib
import json
import os
import platform
import statistics
import struct
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
prior = json.loads(Path("results/top10.json").read_text())
names = ("AM_drawFline", "R_RenderSegLoop")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def code_size(path):
    data = path.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    stride, count = struct.unpack_from("<HH", data, 46)
    sections = [
        struct.unpack_from("<10I", data, start + i * stride) for i in range(count)
    ]
    return sum(s[5] for s in sections if s[2] & 4)


def sample(v, n):
    if n == 512:
        trials = 5 if v in ("gcc20", "tuned") else 1
    else:
        trials = 1 if v == "seven" else 3
    paths = [out / f"{v}.{n}.{i + 1}.json" for i in range(trials)]
    runs = [json.loads(path.read_text()) for path in paths]
    a = runs[0]
    for b in runs:
        assert all(
            b[k] == a[k] for k in ("window", "per_frame", "functions", "image_sha256")
        )
        assert sum(f["insns"] for f in b["functions"]) == b["window"]["steps"]
    # On the new route the first pass validates all images. The four
    # subsequent alternating pairs are a separate timing experiment.
    timed = runs[1:] if n == 512 else runs if trials > 1 else []
    elapsed = [b["elapsed_ns"] for b in timed]
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    lines = Path(str(paths[0]) + ".elf.map").read_text().splitlines()
    funcs = {}
    for name in names:
        (address,) = [int(s.split()[0], 16) for s in lines if s.endswith(" _" + name)]
        if v != "control":
            assert address >= 0x100000 + 376096
        f = next((x for x in a["functions"] if x["name"] == "_" + name), {})
        funcs[name] = dict(
            address=hex(address),
            entries=f.get("entries", 0),
            instructions=f.get("insns", 0),
            **{k: f[k] for k in ("size", "loads", "stores", "branches") if k in f},
        )
    return dict(
        image_sha256=a["image_sha256"],
        elf_sha256=digest(Path(str(paths[0]) + ".elf").read_bytes()),
        executable_bytes=code_size(Path(str(paths[0]) + ".elf")),
        window={
            k: a["window"][k]
            for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
        },
        steps_per_frame=a["per_frame_window"]["steps"],
        functions=funcs,
        elapsed_ns=elapsed,
        host_fps=[round(x, 3) for x in fps],
        median_host_fps=round(statistics.median(fps), 3) if fps else None,
    )


report = {
    k: prior[k]
    for k in (
        "i960",
        "ftlc",
        "gcc",
        "profiler_sha256",
        "preprocessed_sha256",
        "wad_sha256",
    )
}
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"
for name, expected in report["profiler_sha256"].items():
    assert digest((tools / name).read_bytes()) == expected, name
for name, expected in report["preprocessed_sha256"].items():
    assert digest((out / (name + ".c")).read_bytes()) == expected, name
sources = set(prior["source_sha256"]) | {
    "experiments/ten/lower.py",
    "experiments/ten/study.sh",
    "experiments/engine/study.sh",
    "run.sh",
}
sources.update(str(p) for p in Path("experiments/tune").iterdir() if p.is_file())
report.update(
    i960=subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
    source_sha256={p: digest(Path(p).read_bytes()) for p in sorted(sources)},
    host=platform.platform(),
    pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
    warm=8,
    doom={},
)
for n in (168, 2000, 512):
    held = n == 512
    variants = (
        "control gcc20 gcc10 ir20 tuned mix seven" if held else "gcc10 ir20 tuned seven"
    )
    rows = {v: sample(v, n) for v in variants.split()}
    if held:
        ref = json.loads((out / "control.512.1.json").read_text())
        hashes = digest("".join(x["hash"] for x in ref["per_frame"]).encode())
        keys = digest(Path("experiments/tune/route.txt").read_bytes())
        assert all(f["entries"] > 0 for f in rows["tuned"]["functions"].values())
    else:
        keys = prior["doom"][str(n)]["keys_sha256"]
        hashes = prior["doom"][str(n)]["hashes_sha256"]
    for name in names:
        assert len({r["functions"][name]["entries"] for r in rows.values()}) == 1
        assert (
            rows["tuned"]["functions"][name]["instructions"]
            == rows["seven"]["functions"][name]["instructions"]
        )
    for old, new in (("ir20", "tuned"), ("mix", "seven")):
        if old in rows:
            base = rows[old]
            before = base["window"]["steps"]
        else:
            base = prior["doom"][str(n)]["runs"][old]
            before = round(base["per_frame"]["steps"] * (n - 8))
        change = 0
        for name in names:
            f = base["functions"][name]
            g = rows[new]["functions"][name]
            assert f["entries"] == g["entries"]
            change += f["instructions"] - g["instructions"]
        assert change == before - rows[new]["window"]["steps"], (
            n,
            new,
            change,
            before - rows[new]["window"]["steps"],
        )
    report["doom"][str(n)] = dict(
        frames_matched=n, keys_sha256=keys, hashes_sha256=hashes, runs=rows
    )
subprocess.run(["pypy3", "experiments/tune/direct.py", str(out)], check=True)
report["direct"] = json.loads((out / "direct-tune.json").read_text())
(out / "tune.json").write_text(json.dumps(report, indent=2) + "\n")
