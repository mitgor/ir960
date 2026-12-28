"""Small reproducibility record. Keep game code, binaries and WAD local."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name):
    return json.loads((out / name).read_text())


report = {
    "i960": subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
    "ftlc": Path("ftlc.rev").read_text().strip()
    + " -O2 IR960_UNROLL=a (column and engine2 use 2, engine4 uses 4 for the column)",
    "gcc": "3.3.6 patched3 -mrp -mold-align -O2 -funroll-loops -fno-strict-aliasing -ffreestanding -fno-builtin",
    "compiler_sha256": {
        f: digest(Path(f))
        for f in (
            "ir960.py",
            "validate.py",
            "spill.py",
            "volatile.patch",
            "i960fast.py",
        )
    },
    "interpreter_sha256": digest(
        root / "docs/research/i960-doom-offline-profiler/tools/doomrun.py"
    ),
    "inputs_sha256": load("inputs.json"),
    "units_sha256": {p.name: digest(p) for p in sorted(out.glob("*.c"))},
    "direct": load("direct.json"),
    "doom": {str(n): load(f"summary-{n}.json") for n in (168, 2000)},
}
(out / "engine.json").write_text(json.dumps(report, indent=2) + "\n")
print("Saved", out / "engine.json")
