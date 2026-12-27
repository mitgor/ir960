"""Audit four linked engines, validate attribution, and retain every timed trial."""

import hashlib
import json
import os
import platform
import re
import statistics
import struct
import subprocess
import sys
from pathlib import Path

from experiments.six.lower import passes

variants = {
    "gcc30": "Optimized GCC for all 30",
    "sixcc": "Optimized GCC for six, prior IR960 for the other 24",
    "previous": "IR960 before tuning the six",
    "candidate": "IR960 with all six passes",
}
# Executable sections from the linked controls of the previous study.
# A single relocatable link changes ELF metadata but must preserve .text.
controls = {
    "gcc30": "24ae2294ba3c5b901680f73cc8cce68d602c6210333df5922152e8e462b0c25f",
    "previous": "5fcf319d5ee296dfdab96b31de538681f30cceae67035f5b09225766d5f7db05",
}
prior = Path("results/four.json")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(path, variant, names=passes):
    data = path.read_bytes()
    start = struct.unpack_from("<I", data, 32)[0]
    stride, count = struct.unpack_from("<HH", data, 46)
    sections = [
        struct.unpack_from("<10I", data, start + i * stride) for i in range(count)
    ]
    (code,) = [s for s in sections if s[2] & 4]
    assert code[3] == 0x100000
    text = data[code[4] : code[4] + code[5]]
    digest = hashlib.sha256(text).hexdigest()
    if variant in controls:
        assert digest == controls[variant], variant
    symbols = Path(str(path) + ".map").read_text()
    addresses = {}
    for name in [*names, "P_MobjThinker"]:
        (address,) = re.findall(r"^\s*(0x\w+)\s+_" + name + r"$", symbols, re.M)
        addr = int(address, 16)
        # The original v20 text occupies the first 373,104 bytes.
        assert code[3] + 373104 <= addr < code[3] + len(text), (name, address)
        addresses[name] = hex(addr)
    assert struct.unpack_from("<I", text, 0x22358)[0] == int(
        addresses["P_MobjThinker"], 16
    )
    return dict(executable_bytes=len(text), text_sha256=digest, addresses=addresses)


def sample(out, v, n, reference, *, names=passes, optional=(), repetitions=4):
    trials = repetitions if n in (640, 2000) else 1
    paths = [out / f"{v}.{n}.{i}.json" for i in range(1, trials + 1)]
    runs = [json.loads(path.read_text()) for path in paths]
    a = runs[0]
    old = reference["doom"][str(n)]
    assert a["image_sha256"] == sha(out / f"{v}.o")
    expected = hashlib.sha256(
        "".join(f["hash"] for f in a["per_frame"]).encode()
    ).hexdigest()
    assert expected == old["hashes_sha256"]
    assert sum(f["insns"] for f in a["functions"]) == a["window"]["steps"]
    assert a["window"]["steps"] == sum(f["steps"] for f in a["per_frame"][8:])
    for trial in runs:
        assert trial["frames"] == len(trial["per_frame"]) == n and trial["warm"] == 8
        assert trial["status"] == "stopped at frame limit" and trial["elapsed_ns"] > 0
        assert trial["wad_sha256"] == reference["wad_sha256"]
        assert all(
            trial[k] == a[k]
            for k in ("window", "per_frame", "functions", "image_sha256")
        )
    elf = Path(str(paths[0]) + ".elf")
    functions = {}
    for name in names:
        observed = [f for f in a["functions"] if f["name"] == "_" + name]
        if not observed and name in optional:
            # The replay did not visit this entry. Its linked address is
            # checked independently, and dynamic cost is zero.
            functions[name] = dict(
                instructions=0, entries=0, size=None, loads=0, stores=0, branches=0
            )
            continue
        (f,) = observed
        assert f["entries"] > 0
        functions[name] = dict(
            instructions=f["insns"],
            **{k: f[k] for k in ("entries", "size", "loads", "stores", "branches")},
        )
    other = sorted(
        (f["name"], f["entries"], f["insns"])
        for f in a["functions"]
        if f["name"].removeprefix("_") not in names
    )
    elapsed = [run["elapsed_ns"] for run in runs] if trials > 1 else []
    fps = [(n - 8) * 1e9 / t for t in elapsed]
    window = {
        k: a["window"][k]
        for k in ("steps", "calls", "loads", "stores", "imiss", "dmiss_rd")
    }
    if v in controls:
        key = "opt" if v == "previous" else v
        assert window == old["runs"][key]["window"], (v, n)
    return dict(
        image_sha256=a["image_sha256"],
        elf_sha256=sha(elf),
        **inspect(elf, v, names),
        functions=functions,
        six_instructions=sum(f["instructions"] for f in functions.values()),
        window=window,
        steps_per_frame=window["steps"] / (n - 8),
        elapsed_ns=elapsed,
        host_fps=fps,
        median_host_fps=statistics.median(fps) if fps else None,
    ), other


def workload(out, n, key, reference):
    rows = {}
    other = {}
    for v in variants:
        rows[v], other[v] = sample(out, v, n, reference)
    for name in passes:
        f = {v: row["functions"][name] for v, row in rows.items()}
        assert len({x["entries"] for x in f.values()}) == 1, (name, n)
        assert f["sixcc"] == f["gcc30"], (name, n)
    ir = rows["candidate"]
    for v in ("previous", "sixcc"):
        assert other[v] == other["candidate"], (n, v)
        assert (
            rows[v]["window"]["steps"] - ir["window"]["steps"]
            == rows[v]["six_instructions"] - ir["six_instructions"]
        )
    old = reference["doom"][str(n)]
    assert sha(key) == old["keys_sha256"]
    return dict(
        frames_matched=n,
        keys_sha256=sha(key),
        hashes_sha256=old["hashes_sha256"],
        runs=rows,
    )


def record(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    reference = json.loads(prior.read_text())
    for name, digest in reference["profiler_sha256"].items():
        assert sha(tools / name) == digest
    for name in ("opt", "gcc30"):
        assert (
            sha(out.parent / "next" / (name + ".o"))
            == reference["doom"]["2000"]["runs"][name]["image_sha256"]
        )
    keys = {
        168: tools / "keys.txt",
        512: Path("experiments/tune/route.txt"),
        640: Path("experiments/three/route.txt"),
        2000: tools / "keys3.txt",
    }
    sources = set(reference["source_sha256"])
    for directory in ("experiments/six", "experiments/engine", "experiments/ten"):
        sources.update(str(p) for p in Path(directory).iterdir() if p.is_file())
    sources.update(["bench.py", "i960fast.py", "experiments/link-tool"])
    report = {
        k: reference[k]
        for k in ("ftlc", "gcc", "profiler_sha256", "wad_sha256", "warm")
    }
    report.update(
        prior_sha256=sha(prior),
        i960=subprocess.check_output(
            ["git", "-C", root, "rev-parse", "HEAD"], text=True
        ).strip(),
        host=platform.platform(),
        pypy=subprocess.check_output(["pypy3", "--version"], text=True).strip(),
        source_sha256={s: sha(Path(s)) for s in sorted(sources)},
        assembly_sha256={name: sha(out / (name + ".six.s")) for name in passes},
        inputs=json.loads((out.parent / "inputs.json").read_text()),
        wall_source_sha256=sha(out.parent / "r_segs.gcc.c"),
        selected=list(passes),
        variants=variants,
        direct=json.loads((out / "direct.json").read_text()),
        renderer=json.loads((out / "renderer.json").read_text()),
        doom={str(n): workload(out, n, key, reference) for n, key in keys.items()},
    )
    (out / "six.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
