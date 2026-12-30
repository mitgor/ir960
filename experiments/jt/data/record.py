"""Audit replays, linker choices, control identities and frame-by-frame counts."""

import argparse
from array import array
from bisect import bisect_right
from collections import Counter
from pathlib import Path
import json
import platform
import re
import subprocess
import sys
from experiments.jt.doom.record import analyze, read, sha
from tools.cache_order import objects
from experiments.jt.data.guards import check
from experiments.jt.data.regression import compare

GCC = ("plain", "o2", "o3")
PRIOR = ("cost-auto", "hybrid-auto")


def hotspots(out, variant):
    """Independently replay the cold trace and attribute misses to text symbols."""
    entries = []
    for line in (out / (variant + ".sym")).read_text().splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] == "T" and parts[2].startswith("_"):
            entries.append((int(parts[0], 16), parts[2]))
    starts = [a for a, _ in entries]
    words = array("I", (out / (variant + ".refs")).read_bytes())
    assert words.itemsize == 4 and sys.byteorder == "little" and len(words) % 2 == 0
    misses = [Counter(), Counter()]
    tags, valid = [-1] * 256, [0] * 256
    for i in range(0, len(words), 2):
        address = words[i] & 0x7FFFFFFF
        store = words[i] >> 31
        tag = address >> 4
        slot, bit = tag & 255, 1 << ((address >> 2) & 3)
        if tags[slot] != tag:
            if not store:
                tags[slot], valid[slot] = tag, bit
        elif store or valid[slot] & bit:
            continue
        else:
            valid[slot] |= bit
        misses[store][words[i + 1]] += 1
    result = {"references": len(words) // 2}
    for name, pcs in zip(("read", "write"), misses):
        symbols = Counter()
        for pc, count in pcs.items():
            index = bisect_right(starts, pc) - 1
            assert index >= 0
            symbols[entries[index][1]] += count
        result[name] = dict(total=sum(pcs.values()), top=dict(symbols.most_common(12)))
    return result


def verify_map(out, banks, order):
    rows = list(objects(out / "new.map", out.parent / "six"))
    assert [r[0] for r in rows] == order["order"] and len(rows) == 30
    end = 0
    for name, start, size, align in rows:
        assert start == (end + align - 1) // align * align, name
        end = start + size
    assert end * 16 == order["span_bytes"]
    if banks is None:
        return
    for n in ("640", "2000"):
        for t in (1, 2):
            text = (out / f"data.{n}.{t}.json.elf.map").read_text()
            actual = {
                name: int(addr, 16)
                for addr, name in re.findall(r"^\s+(0x\w+)\s+(_ir_\w+)$", text, re.M)
            }
            for name, addr in banks["addresses"].items():
                assert actual[name] == addr, (n, name)


def record(out, experimental=False):
    profiles = PRIOR if experimental else ("cost-auto",)
    variants = (*GCC, *PRIOR, "new")
    if experimental:
        variants += ("data",)
    old = Path("results/jt-auto.json")
    cost = Path("results/jt-cost.json")
    prev, controls = read(old), read(cost)
    ref = read(Path("results/swift.json"))
    info = {
        k: prev[k]
        for k in (
            "profiler_sha256",
            "wad_sha256",
            "cache_model",
            "warm",
            "training_frames_640",
        )
    }
    info.update(
        prior_sha256=sha(old),
        controls_sha256=sha(cost),
        host=platform.machine(),
        pypy=subprocess.check_output(
            ["pypy3", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip(),
        direct=read(out / "direct.json"),
        guards=check(out),
        preferred={"general": "new", "swift": "hybrid-auto"},
        hotspots={v: hotspots(out, v) for v in profiles},
        data_plan=read(out / "banks.json") if experimental else None,
        code_plan=read(out / "new.plan.json"),
        traces={
            x: sha(out / x) for x in ("train.lines", *(v + ".refs" for v in profiles))
        },
        doom={},
    )
    assert sum(info["direct"]["cases_per_compiler"].values()) == 13468
    verify_map(out, info["data_plan"], info["code_plan"])
    if experimental:
        original = info["hotspots"]["hybrid-auto"]
        assert [original[k]["total"] for k in ("read", "write")] == info["data_plan"][
            "original"
        ][:2]
    for n in ("640", "2000"):
        last = prev["doom"][n]
        route = info["doom"][n] = {
            k: last[k] for k in ("keys_sha256", "hashes_sha256", "frames_matched")
        }
        runs = route["runs"] = {}
        for v in variants:
            row = runs[v] = analyze(out, v, int(n), ref)
            if v in GCC + PRIOR:
                expected = (controls["doom"][n] if v in GCC else last)["runs"][v]
                for key in ("image_sha256", "text_sha256", "window"):
                    assert row[key] == expected[key], (n, v, key)
            f = row["complete_3d"]
            print(
                n,
                v,
                row["text_bytes"],
                row["linked_bytes"],
                f["median_steps"],
                *[round(f[k] / f["frames"]) for k in ("imiss", "dmiss_rd", "dmiss_wr")],
                round(f["median_host_fps"], 2),
            )
        assert runs["new"]["text_bytes"] == info["code_plan"]["span_bytes"]
        if not experimental:
            continue
        assert runs["data"]["text_bytes"] == runs["hybrid-auto"]["text_bytes"]
        assert runs["data"]["linked_bytes"] <= runs["hybrid-auto"]["linked_bytes"]
        for t in (1, 2):

            def series(v):
                frames = read(out / f"{v}.{n}.{t}.json")["per_frame"]
                return [
                    (f["steps"], f.get("render_steps"), f.get("imiss")) for f in frames
                ]

            assert series("data") == series("hybrid-auto")
    checks = {"new": compare(info, "cost-auto", "new")}
    if experimental:
        checks["data"] = compare(info, "hybrid-auto", "data")
    info["regression_checks"] = checks
    for name, result in checks.items():
        print(
            name,
            "review" if result["flagged_routes"] else "pass",
            result["flagged_routes"],
        )
    (out / "results.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--experimental-data-placement", action="store_true")
    args = parser.parse_args()
    record(args.out, args.experimental_data_placement)
