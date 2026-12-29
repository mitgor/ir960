"""Measure checked board payloads and replay gzip with fixed buffers."""

from pathlib import Path
import sys
import json
import shutil
from experiments.ftlc053.rtems import instrument, cache, measure, direct
from ports.rtems.gzip import record, boundaries
from ports.rtems.gzip.cache import cases, read, replay


def kernel(r, out, src):
    emu = instrument(src, out / "emu")
    result = {}
    flags = json.loads((out / "gcc/accele160/experiments.json").read_text())["flags"]
    assert flags == ["-O3", "-funroll-loops"]
    for key in ("gcc", "prior", "next"):
        d = out / key
        row = measure(d, "all_o3", emu)
        row.update(cache((d / "all_o3.trace").read_text()))
        print(key, {k: v for k, v in row.items() if k != "functions"}, flush=True)
        counts = {k: v["entries"] for k, v in row["functions"].items()}
        if key == "gcc":
            expected = counts
        else:
            assert counts == expected
            row["checks"] = direct(r / "ten", d)
            assert sum(row["checks"].values()) == 941
        result[key] = row
    (out / "kernel.json").write_text(json.dumps(result, indent=2) + "\n")


def gzip(r, out):
    base = read("compact.json")
    now = json.loads((out / "codec/results.json").read_text())
    assert now["inputs"] == base["inputs"] and now["runs"]["o3u"] == base["runs"]["o3u"]
    variants = {
        "o3u": base["runs"]["o3u"],
        "prior": base["runs"]["ir"],
        "next": now["runs"]["ir"],
    }
    for key, path in zip(
        variants, (r / "cache/o3u", r / "gzip-compact/tuned", out / "codec/tuned")
    ):
        for ext in (".elf", ".sym"):
            shutil.copy(path.with_suffix(ext), out / "cache" / (key + ext))
    data = replay(
        r,
        out / "cache",
        variants,
        base,
        cases((r / "gzip-fast/compiler.bin").read_bytes()),
    )
    for _ in range(4):
        boundaries.check(out / "codec")
        boundaries.SCRATCH += 4
    (out / "gzip.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    action = sys.argv[1]
    args = list(map(Path, sys.argv[2:]))
    if action == "kernel":
        kernel(*args)
    elif action == "record":
        record.record(args[0] / "codec", args[1], True)
    elif action == "gzip":
        gzip(*args)
