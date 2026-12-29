"""Measure progress against dae49b0 separately from restoring a0fb296."""

import json
from pathlib import Path
import sys
from experiments.jt.icache.record import record


def evaluate(result, key="live"):
    routes = result["doom"]
    if set(routes) != {"640", "2000"}:
        raise ValueError("Both routes required")
    # Keep the original, stricter selection and its per-route flags.
    progress = {}
    for n, route in routes.items():
        new = route["runs"][key]["complete_3d"]
        old = route["runs"]["next"]["complete_3d"]
        if new["frames"] != old["frames"]:
            raise ValueError("Frame counts differ")
        progress[n] = dict(
            lower_imiss=new["imiss"] < old["imiss"],
            below_target=new["median_steps"] < 300000,
            fps_held=new["median_host_fps"] >= old["median_host_fps"],
        )
    result["versus_previous"] = progress
    result["both_improved"] = all(all(v.values()) for v in progress.values())


if __name__ == "__main__":
    out = Path(sys.argv[1])
    key = sys.argv[2]
    if key not in ("live", "sparse"):
        raise ValueError(key)
    result = record(out, (key,), f"{key}-time.sh", ("next",))
    evaluate(result, key)
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Both routes improved against previous", result["both_improved"])
    print("Selection with compact ceiling", result["selected"])
