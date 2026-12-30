"""Audit the shared-table renderer with only static data placement changed."""

import json
import statistics
import sys
from pathlib import Path

from experiments.jt.icache.balance_report import plan, static_range
from experiments.jt.icache.record import check_entries, read, record, sha


def evaluate(routes):
    """For data placement compare to the unpadded renderer on each route."""
    if set(routes) != {"640", "2000"}:
        raise ValueError("Both routes required")
    for route in routes.values():
        runs = route["runs"]
        old, new = (runs[k]["complete_3d"] for k in ("sparse", "offset"))
        if old["frames"] != new["frames"]:
            raise ValueError("Unmatched frames")
        route["placement"] = {
            "instructions": new["median_steps"] == old["median_steps"] < 300000
            and new["steps"] == old["steps"],
            "icache": new["imiss"] == old["imiss"],
            "dcache": new["dmiss_rd"] + new["dmiss_wr"]
            < old["dmiss_rd"] + old["dmiss_wr"],
            "fps": new["median_host_fps"] >= old["median_host_fps"],
        }
    return (
        "offset"
        if all(all(r["placement"].values()) for r in routes.values())
        else "sparse"
    )


def verify_layout(out, layout):
    # All local inputs to the two links must match, except the trailing padding.
    order = (out / "sparse/compact.rsp").read_text()
    assert order == (out / "offset/compact.rsp").read_text()
    for line in order.splitlines():
        if line.startswith("/out/"):
            name = Path(line).name
            assert sha(out / "sparse" / name) == sha(out / "offset" / name)
    assert layout["image_sha256"] == sha(out / "sparse.o")
    assert layout["trace_sha256"] == sha(out / "sparse.refs")
    old, new = (out / f"{v}.640.1.json.elf" for v in ("sparse", "offset"))
    assert check_entries(old) == check_entries(new)
    for path, pad in ((old, 0), (new, layout["padding"])):
        assert static_range(Path(str(path) + ".map")) == tuple(
            layout[k] + pad for k in ("start", "end")
        )


def cpu_samples(out, key, n, view):
    samples = []
    for trial, elapsed in enumerate(view["elapsed_ns"], 1):
        base = out / f"{key}.{n}.{trial}"
        sample = read(Path(str(base) + ".host"))
        frames = read(Path(str(base) + ".json"))["per_frame"][8:]
        selected = [f for f in frames if f["render_steps"]]
        assert len(selected) == view["frames"]
        assert sum(f["frame_ns"] for f in selected) == elapsed
        cpu = sum(f["cpu_ns"] for f in selected)
        assert cpu > 0
        sample.update(cpu_ns=cpu, cpu_to_wall=cpu / elapsed)
        samples.append(sample)
    return {
        "trials": samples,
        "median_cpu_to_wall": statistics.median(s["cpu_to_wall"] for s in samples),
    }


def report(out):
    result = record(out, ("offset",), "offset-time.sh", ("sparse",), control="sparse")
    layout = result["layout"] = read(out / "layout.json")
    verify_layout(out, layout)
    for n, route in result["doom"].items():
        runs = route["runs"]
        assert (
            runs["offset"]["linked_bytes"] - runs["sparse"]["linked_bytes"]
            == layout["padding"]
        )
        frames = None
        for key, run in runs.items():
            raw = read(out / f"{key}.{n}.1.json")["per_frame"][8:]
            current = [(f["steps"], f["render_steps"], f["imiss"]) for f in raw]
            if frames is None:
                frames = current
            assert current == frames
            run["host_cpu"] = cpu_samples(out, key, n, run["complete_3d"])
    # Preserve the older instruction-cache target separately. An unchanged
    # instruction stream can only tie the current shared-table control.
    result["compact_selected"] = result.pop("selected")
    result["selected"] = evaluate(result["doom"])
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Selected", result["selected"])


if __name__ == "__main__":
    action, path = sys.argv[1:]
    if action == "plan":
        plan(Path(path), "sparse")
    elif action == "report":
        report(Path(path))
    else:
        raise ValueError(action)
