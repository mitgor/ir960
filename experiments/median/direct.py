"""Exercise the private entries alongside the original linked suites."""

import json
import sys
from pathlib import Path
from experiments.median.probes import check
from experiments.frames.direct import run, extra, Probe, opaque, tall_posts

if __name__ == "__main__":
    out = Path(sys.argv[1])
    variants = ("frames", "median", "gcc30")
    run(out, variants)
    extra(out, variants)
    checks = {
        f.__name__: f(Probe(out / "median.168.1.json.elf"))
        for f in (opaque, tall_posts)
    }
    checks.update(check(out / "frames.168.1.json.elf", out / "median.168.1.json.elf"))
    print(checks)
    (out / "cache.json").write_text(json.dumps(checks, indent=2) + "\n")
