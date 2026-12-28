"""Exercise the private entries alongside the original linked suites."""

import json
import sys
from pathlib import Path
from experiments.median.probes import check
from experiments.fast.probes import check as check_fast
from experiments.frames.direct import run, extra, Probe, opaque, tall_posts

if __name__ == "__main__":
    out = Path(sys.argv[1])
    variants = ("median", "fast", "gcc30")
    run(out, variants)
    extra(out, variants)
    checks = {
        f.__name__: f(Probe(out / "fast.168.1.json.elf")) for f in (opaque, tall_posts)
    }
    checks.update(check(out / "median.168.1.json.elf", out / "fast.168.1.json.elf"))
    checks.update(
        check_fast(out / "median.168.1.json.elf", out / "fast.168.1.json.elf")
    )
    print(checks)
    (out / "cache.json").write_text(json.dumps(checks, indent=2) + "\n")
