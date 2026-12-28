"""Remeasure both GCC controls, the previous release and the tuned kernel."""

import json
from pathlib import Path
import sys
from ports.rtems.ten.direct import direct
from ports.rtems.ten.record import measure, symbol
from ports.rtems.nine.tune import DIGESTS


def nine(result):
    rows = result["functions"]
    values = [rows[k] for k in DIGESTS]
    return {k: sum(r[k] for r in values) for k in ("instructions", "bytes")}


def record(out):
    base = out.parent / "ten"
    data = {"checks": direct(base, out)}
    previous = json.loads((Path(__file__).parents[1] / "ten/results.json").read_text())
    for name in ("all_o2", "all_unrolled", "mixed"):
        old = "ir" if name == "mixed" else "ir_" + name
        for key in (old,) if name == "mixed" else (name, old):
            if measure(base, key) != previous[key]:
                raise ValueError(f"baseline changed: {key}")
        for clock in ("Seconds", "Ticks"):
            if symbol(out / (name + ".sym"), f"__Watchdog_{clock}_chain") % 16:
                raise ValueError("unaligned watchdog")
        result = measure(out, name, base / "emu/build/accele160-emu")
        for f, r in result["functions"].items():
            ref = previous[old]["functions"][f]
            if r["entries"] != ref["entries"] or (f not in DIGESTS and r != ref):
                raise ValueError(f)
        summary = dict(previous=nine(previous[old]), tuned=nine(result))
        if name != "mixed":
            summary["gcc"] = nine(previous[name])
        print(name, summary, result["kernel_instructions"], flush=True)
        data[name] = dict(nine=summary, **result)
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
