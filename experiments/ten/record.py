"""Write the replay receipt without including binaries, game code or WAD data."""

import hashlib
import json
import os
import platform
import struct
import subprocess
import sys
from pathlib import Path
from statistics import median

from prepare import names, units

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"
prior = json.loads(Path("results/engine.json").read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def executable(path):
    data = path.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    stride, count = struct.unpack_from("<HH", data, 46)
    sections = [
        struct.unpack_from("<10I", data, start + i * stride) for i in range(count)
    ]
    return sum(s[5] for s in sections if s[2] & 4)


def load(v, n, trial):
    return json.loads((out / f"{v}-{n}-{trial}.json").read_text())


def counts(run):
    result = {name: [0, 0] for name in names}
    assert sum(x["insns"] for x in run["functions"]) == run["window"]["steps"]
    for x in run["functions"]:
        symbol = x["name"].removeprefix("_")
        if symbol in result:
            result[symbol][0] += x["entries"]
            result[symbol][1] += x["insns"]
    return result


def summarize(v, n):
    trials = (
        [load(v, n, 1)] if v in ("full", "mix") else [load(v, n, i) for i in (1, 2, 3)]
    )
    run = trials[0]
    for r in trials:
        for field in ("image_sha256", "window", "per_frame", "wad_sha256"):
            assert r[field] == run[field], (v, n, field)
        assert counts(r) == counts(run)
    elapsed = [r["elapsed_ns"] for r in trials]
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    f = out / f"{v}-{n}-1.json.elf"
    mapping = Path(str(f) + ".map").read_text().splitlines()

    def address(k):
        (a,) = [int(s.split()[0], 16) for s in mapping if s.endswith(" _" + k)]
        return hex(a)

    totals = counts(run)
    return dict(
        image_sha256=run["image_sha256"],
        elf_sha256=digest(f),
        executable_bytes=executable(f),
        window_ns=elapsed,
        host_fps=fps,
        median_host_fps=median(fps),
        per_frame={
            k: run["per_frame_window"][k]
            for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
        },
        ten_instructions=sum(y[1] for y in totals.values()),
        functions={
            k: dict(address=address(k), entries=a, instructions=b)
            for k, (a, b) in totals.items()
        },
    )


def workload(n):
    rows = {v: summarize(v, n) for v in ("full", "gcc10", "gcc20", "ir20")}
    if choices:
        rows["mix"] = summarize("mix", n)
        for k, c in choices.items():
            src = "ir20" if c == "ir" else "gcc10"
            assert (
                rows["mix"]["functions"][k]["instructions"]
                == rows[src]["functions"][k]["instructions"]
            )
    ref = prior["doom"][str(n)]
    for key in names:
        assert len({r["functions"][key]["entries"] for r in rows.values()}) == 1
    # gcc10 and ir20 use the exact same support image. Attribute 100% of
    # the observed difference to the new functions or stop the study.
    ir = rows["ir20"]
    gcc = rows["gcc10"]
    assert (
        ir["ten_instructions"] - gcc["ten_instructions"]
        == load("ir20", n, 1)["window"]["steps"]
        - load("gcc10", n, 1)["window"]["steps"]
    )
    return dict(
        frames_matched=n,
        warm=8,
        hashes_sha256=ref["hashes_sha256"],
        keys_sha256=ref["keys_sha256"],
        runs=rows,
    )


choices = json.loads((out / "mix.json").read_text()) if "--mix" in sys.argv else {}
files = [
    Path(n)
    for n in (
        "ir960.py",
        "validate.py",
        "modules.py",
        "volatile.patch",
        "experiments/ten/module.patch",
        "experiments/ten/profile.py",
        "experiments/ten/reviewed.json",
    )
]
record = dict(
    i960=subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
    host=platform.system() + " " + platform.machine(),
    pypy=subprocess.check_output(
        ["pypy3", "--version"], text=True, stderr=subprocess.STDOUT
    ).strip(),
    ftlc=prior["ftlc"].split()[0] + " -O2 -S --emit-ir",
    gcc=prior["gcc"] + " -fcommon -std=gnu99",
    source_sha256={str(f): digest(f) for f in files},
    profiler_sha256={f: digest(tools / f) for f in ("doomrun.py", "i960fast.py")},
    preprocessed_sha256={u: digest(out / (u + ".c")) for u in units},
    wad_sha256=prior["doom"]["168"]["wad_sha256"],
    exploratory_mix=choices,
    ranking=json.loads((out / "ranking.json").read_text()),
    doom={str(n): workload(n) for n in (168, 2000)},
)
(out / "top10.json").write_text(json.dumps(record, indent=2) + "\n")
print("Saved", out / "top10.json")
