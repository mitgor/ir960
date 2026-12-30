"""Use the existing emulator hooks with the RAM1 engine's relocated ELF."""

import hashlib
import json
import os
import sys
from pathlib import Path

out = Path(sys.argv[1]).resolve()
v, n = sys.argv[2:]
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"
source = tools / "doomrun.py"
program = source.read_text().replace("TEXT = 0x100000;", "TEXT = 0x810000;")
a = program.index("elf = a.out + '.elf'")
b = program.index("d = open(elf", a)
program = program[:a] + "elf = a.image\n" + program[b:]
dest = out / f"{v}-{n}.json"
oracle = json.loads(Path("results/ftlc055.json").read_text())
keys = Path("experiments/three/route.txt") if n == "640" else tools / "keys3.txt"
sys.argv = [
    str(source),
    "--image",
    str(out / f"{v}-sim.elf"),
    "--ld",
    "unused",
    "--nm",
    str(out / "nm"),
    "--frames",
    n,
    "--warm",
    "8",
    "--max-read",
    "4096",
    "--keys",
    keys.read_text().strip(),
    "--wad",
    str(Path(os.environ["I960_WORK"]) / "wad-pinned/freedoom1.wad"),
    "--out",
    str(dest),
]
scope = {"__name__": "__main__", "__file__": str(source)}
exec(compile(program, str(source), "exec"), scope)  # noqa: S102 - local benchmark source
data = scope["out"]
assert data["frames"] == int(n)
assert data["guest_heap"] < 0x660000
assert data["wad_sha256"] == oracle["wad_sha256"]
assert (
    hashlib.sha256("".join(f["hash"] for f in data["per_frame"]).encode()).hexdigest()
    == oracle["doom"][n]["hashes_sha256"]
)
print("VERIFIED", v, n, data["guest_heap"], data["wad_reads"])
