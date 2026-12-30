"""Measure compact and packed gzip at matching cold buffer addresses."""

import json
from pathlib import Path
import shutil
import sys
from ports.rtems.gzip import boundaries
from ports.rtems.gzip.cache import cases, replay, read


def compare(root, out):
    base = read("packed.json")
    inputs = cases((root / "gzip-fast/compiler.bin").read_bytes())
    variants = {k: base["runs"][k] for k in ("gcc", "hot", "o3", "o3u")}
    variants["packed"] = base["runs"]["ir"]
    for v in variants:
        for ext in (".elf", ".sym"):
            shutil.copy(root / "cache" / (v + ext), out)
    folder = root / "gzip-compact"
    report = json.loads((folder / "results.json").read_text())
    assert report["inputs"] == base["inputs"]
    variants["compact"] = report["runs"]["ir"]
    for ext in (".elf", ".sym"):
        shutil.copy(folder / ("tuned" + ext), out / ("compact" + ext))
    original = boundaries.SCRATCH
    try:
        for offset in (0, 4, 8, 12):
            boundaries.SCRATCH = original + offset
            boundaries.check(folder)
    finally:
        boundaries.SCRATCH = original
    data = replay(root, out, variants, base, inputs)
    old = read("cache.json")
    assert all(data[k] == old[k] for k in variants if k != "compact")
    (out / "gzip.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
