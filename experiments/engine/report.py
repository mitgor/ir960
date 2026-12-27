"""Require exact control hashes for each replay, verify linkage and count calls."""

import hashlib
import json
import os
import struct
import sys
from pathlib import Path

out = Path(sys.argv[1])
n = int(sys.argv[2])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_size(elf):
    data = elf.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    size, count = struct.unpack_from("<HH", data, 46)
    return sum(
        struct.unpack_from("<I", data, start + i * size + 20)[0]
        for i in range(count)
        if struct.unpack_from("<I", data, start + i * size + 8)[0] & 4
    )


game = [
    "doom_column_c",
    "doom_span",
    "doom_screen_copy",
    "FixedMul",
    "M_ClearBox",
    "M_AddToBox",
    "P_AproxDistance",
    "R_PointOnSide",
]
runtime = ["doom_nl_memcpy", "doom_nl_memset"]
groups = {
    "control": [],
    "column": game[:1],
    "engine2": game,
    "engine4": game,
    "engine": game,
    "hotengine": game,
    "full": game + runtime,
    "hot": game + runtime,
}
prev = json.loads(Path("results/study.json").read_text())["doom"][str(n)]
tools = Path(os.environ["I960_ROOT"]) / "docs/research/i960-doom-offline-profiler/tools"
assert digest(tools / ("keys.txt" if n == 168 else "keys3.txt")) == prev["keys_sha256"]
report = {}
for v, names in groups.items():
    f = out / f"{v}-{n}.json"
    run = json.loads(f.read_text())
    assert run["status"] == "stopped at frame limit" and run["frames"] == n, (
        v,
        run["status"],
        run["frames"],
    )
    assert run["warm"] == 8 and run["wad_sha256"] == prev["wad_sha256"]
    assert run["image_sha256"] == digest(out / (v + ".o"))
    hashes = [r["hash"] for r in run["per_frame"]]
    assert len(hashes) == n
    if v == "control":
        reference = hashes
        assert (
            hashlib.sha256("".join(hashes).encode()).hexdigest()
            == prev["hashes_sha256"]
        )
    for i, (a, b) in enumerate(zip(reference, hashes), 1):
        if a != b:
            raise ValueError(f"{v}: frame {i} differs, {a} versus {b}")
    elf = Path(str(f) + ".elf")
    entries = json.loads(Path(str(f) + ".entries").read_text())
    mapping = Path(str(elf) + ".map").read_text()
    addresses = {}
    for name in names:
        (address,) = [
            int(s.split()[0], 16)
            for s in mapping.splitlines()
            if s.endswith(" _" + name)
        ]
        assert address >= 0x100000 + 373104, (v, name, hex(address))
        addresses[name] = hex(address)
    counters = {name: entries["_" + name] for name in game + runtime}
    window = run["per_frame_window"]
    if v == "control":
        baseline = counters
    assert counters == baseline, (v, counters, baseline)
    if v in ("control", "column"):
        prior = prev["runs"]["control" if v == "control" else "mixed"]
        assert all(window[key] == prior[key] for key in ("steps", "loads", "stores")), v
    report[v] = dict(
        matched=n,
        text_bytes=text_size(elf),
        image_sha256=run["image_sha256"],
        elf_sha256=digest(elf),
        entries=counters,
        replacements=addresses,
        **{
            k: window[k]
            for k in ("steps", "loads", "stores", "calls", "imiss", "dmiss_rd")
        },
    )
    print(n, v, round(window["steps"], 2), counters)
(out / f"summary-{n}.json").write_text(
    json.dumps(
        dict(
            warm=8,
            keys_sha256=prev["keys_sha256"],
            hashes_sha256=prev["hashes_sha256"],
            wad_sha256=prev["wad_sha256"],
            runs=report,
        ),
        indent=2,
    )
    + "\n"
)
