"""Measure functions from their native linked ranges, including alignment."""

import hashlib
import json
from collections import Counter
import re
import sys
from pathlib import Path
from ports.rtems.check import BASE, run_board, check_report, symbol
from ports.rtems.ten.direct import direct
from ports.rtems.ten.prepare import units


def measure(out, variant, emulator=None):
    b = out.parent
    previous = variant == "prior"
    stem = b / "mixed" if previous else out / variant
    sym = stem.with_suffix(".sym")
    payload = stem.with_suffix(".bin").read_bytes()
    link = stem.with_suffix(".map").read_text()
    emu = emulator or out / "emu/build/accele160-emu"
    log = run_board(
        emu, (b / "boot.bin").read_bytes(), payload, symbol(b / "boot.sym", "park")
    )
    check_report(log, symbol(sym, "__bss_end"))
    trace = [int(ip, 16) for ip in re.findall(r"^ip ([0-9a-f]{8})$", log, re.M)]
    (out / (variant + ".trace")).write_text(log)
    counts = Counter(trace)
    text = int(re.search(r"^\.text\s+0x\w+\s+(0x\w+)", link, re.M)[1], 16)
    if trace[0] != BASE or trace[-1] != BASE + 0x6C or max(trace) >= BASE + text:
        raise ValueError("unexpected kernel control flow")
    rows = {}
    for unit, names in units.items():
        [(a, n)] = re.findall(
            r"^ \.text\s+(0x\w+)\s+(0x\w+) .*?\.a\(score_" + unit + r"\.o\)$",
            link,
            re.M,
        )
        points = [symbol(sym, "_" + f) for f in names] + [int(a, 16) + int(n, 16)]
        if points[0] != int(a, 16):
            raise ValueError(unit)
        for f, start, end in zip(names, points, points[1:]):
            if start >= end or not counts[start]:
                raise ValueError(f)
            rows[f] = dict(
                entries=counts[start],
                bytes=end - start,
                instructions=sum(counts[i] for i in range(start, end, 4)),
            )
    return dict(
        sha256=hashlib.sha256(payload).hexdigest(),
        payload_bytes=len(payload),
        text_bytes=text,
        kernel_instructions=len(trace),
        selected_bytes=sum(x["bytes"] for x in rows.values()),
        selected_instructions=sum(x["instructions"] for x in rows.values()),
        functions=rows,
    )


def record(out):
    data = {"checks": direct(out)}
    for v in (
        "prior",
        "gcc",
        "hot",
        "ir",
        "all_o2",
        "all_unrolled",
        "ir_all_o2",
        "ir_all_unrolled",
    ):
        result = data[v] = measure(out, v)
        print(v, {k: n for k, n in result.items() if k != "functions"}, flush=True)
        for f, row in result["functions"].items():
            if row["entries"] != data["prior"]["functions"][f]["entries"]:
                raise ValueError(f"entry count changed for {f}")
    baseline = json.loads(
        Path(__file__).parents[1].joinpath("verified.json").read_text()
    )
    if data["prior"]["sha256"] != baseline["ir960"]["sha256"]:
        raise ValueError("prior kernel changed")
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
