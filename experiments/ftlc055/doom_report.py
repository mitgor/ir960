"""Audit four rounds of the fixed v20 benchmark without rebuilding RTEMS."""

import argparse
import json
from pathlib import Path

from experiments.ftlc055.card.doom.summary import RANGES
from experiments.ftlc055.record import passes
from experiments.jt.doom.record import analyze, read, sha
from experiments.jt.icache.offset_report import cpu_samples


def report(timed):
    if not __debug__:
        raise RuntimeError("Enable assertions for the replay audit")
    reference = read(Path("results/swift.json"))
    control = read(Path("results/ftlc055.json"))
    shared = sha(timed / "sparse.o") == sha(timed / "port.o")
    variants = ("port", "o3") if shared else ("sparse", "port", "o3")
    result = {"shared_image": shared, "routes": {}}
    for n, ranges in RANGES.items():
        expected = [i for start, end in ranges for i in range(start, end + 1)]
        rows = {}
        for variant in variants:
            row = analyze(timed, variant, n, reference, 4)
            if variant == "o3":
                original = control["doom"][str(n)]["runs"]["o3"]
                for key in ("image_sha256", "text_sha256", "window"):
                    if row[key] != original[key]:
                        raise ValueError(f"{n} GCC control mismatch in {key}")
            frames = read(timed / f"{variant}.{n}.1.json")["per_frame"]
            if [f["frame"] for f in frames[8:] if f["render_steps"]] != expected:
                raise ValueError(f"Unmatched frame set for {variant} on {n}")
            full = row["complete_3d"]
            full["mean_i_misses"] = full["imiss"] / full["frames"]
            full["mean_d_misses"] = (full["dmiss_rd"] + full["dmiss_wr"]) / full["frames"]
            row["host_samples"] = cpu_samples(timed, variant, n, full)
            rows[variant] = row
        old = rows["port" if shared else "sparse"]["complete_3d"]
        result["routes"][str(n)] = {
            "runs": rows,
            "passes": passes(rows["port"]["complete_3d"], old),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timed", type=Path)
    result = report(parser.parse_args().timed)
    print(json.dumps(result, indent=2))
    if not all(route["passes"] for route in result["routes"].values()):
        raise SystemExit(1)
