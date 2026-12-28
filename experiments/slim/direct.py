"""Exercise the private entries alongside the original linked suites."""

import json
import sys
from pathlib import Path
from experiments.lean.probes import walls, tiers
from experiments.slim import wall
from experiments.slim.probes import extra_cases
from experiments.median.probes import check
from experiments.fast.probes import check as check_fast
from experiments.frames.direct import run, extra, Probe, opaque, tall_posts

if __name__ == "__main__":
    out = Path(sys.argv[1])
    variants = ("lean", "slim", "gcc30")
    run(out, variants)
    extra(out, variants)
    checks = {
        f.__name__: f(Probe(out / "slim.168.1.json.elf")) for f in (opaque, tall_posts)
    }
    checks.update(check(out / "lean.168.1.json.elf", out / "slim.168.1.json.elf"))
    checks.update(check_fast(out / "lean.168.1.json.elf", out / "slim.168.1.json.elf"))
    checks["wall_cache"] = walls(out / "slim.168.1.json.elf", wall.LIT, wall.TEXELS)
    checks["wall_tiers"] = tiers(
        out / "lean.168.1.json.elf", out / "slim.168.1.json.elf"
    )
    checks.update(extra_cases(out / "lean.168.1.json.elf", out / "slim.168.1.json.elf"))
    print(checks)
    (out / "cache.json").write_text(json.dumps(checks, indent=2) + "\n")
