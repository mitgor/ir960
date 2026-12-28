"""Flag slower complete 3D views in a matched two-route Doom report."""

import argparse
import json
import math
from pathlib import Path


def compare(report, baseline, candidate, tolerance=1.0):
    """Compare variants measured together. Never average away a route regression."""
    if not 0 <= tolerance < 100:
        raise ValueError("FPS tolerance must be in [0, 100)")
    if baseline == candidate:
        raise ValueError("choose distinct variants")
    routes = {}
    flagged = []
    for n in ("640", "2000"):
        runs = report["doom"][n]["runs"]
        old, new = (runs[v]["complete_3d"] for v in (baseline, candidate))
        if old["frames"] <= 0 or new["frames"] != old["frames"]:
            raise ValueError(f"{n} has inconsistent view counts")
        fps, steps = "median_host_fps", "median_steps"
        for row in (old, new):
            if any(not math.isfinite(row[k]) or row[k] <= 0 for k in (fps, steps)):
                raise ValueError(f"{n} has invalid medians")
        reasons = []
        if new[fps] < old[fps] * (1 - tolerance / 100):
            reasons.append("FPS")
        if new[steps] > old[steps]:
            reasons.append("instructions")
        if reasons:
            flagged.append(n)
        routes[n] = dict(
            fps_change_pct=100 * (new[fps] / old[fps] - 1),
            instruction_delta=new[steps] - old[steps],
            reasons=reasons,
        )
    return dict(
        baseline=baseline,
        fps_tolerance_pct=tolerance,
        routes=routes,
        flagged_routes=flagged,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--fps-tolerance-pct", type=float, default=1.0)
    args = parser.parse_args()
    try:
        result = compare(
            json.loads(args.report.read_text()),
            args.baseline,
            args.candidate,
            args.fps_tolerance_pct,
        )
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(f"cannot compare results ({exc})")
    for route, row in result["routes"].items():
        print(
            route,
            f"FPS {row['fps_change_pct']:+.2f}%",
            f"instructions {row['instruction_delta']:+g}",
            "review " + ", ".join(row["reasons"]) if row["reasons"] else "pass",
        )
    return int(bool(result["flagged_routes"]))


if __name__ == "__main__":
    raise SystemExit(main())
