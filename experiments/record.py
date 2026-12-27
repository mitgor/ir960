"""Summarize replay evidence while leaving images and commercial assets local."""

import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

out = Path(sys.argv[1])
root = Path(os.environ["I960_ROOT"])
tools = root / "docs/research/i960-doom-offline-profiler/tools"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_size(path):
    data = path.read_bytes()
    (start,) = struct.unpack_from("<I", data, 32)
    size, n = struct.unpack_from("<HH", data, 46)
    return sum(
        struct.unpack_from("<I", data, start + i * size + 20)[0]
        for i in range(n)
        if struct.unpack_from("<I", data, start + i * size + 8)[0] & 4
    )


report = json.loads((out / "report.json").read_text())
report["source"] = {
    "i960": subprocess.check_output(
        ["git", "-C", root, "rev-parse", "HEAD"], text=True
    ).strip(),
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
    "gcc": "3.3.6 patched3 -mrp -ffreestanding -O2 and -O2 -funroll-loops, runner -Os -fno-builtin",
    "ftlc": "17864652475cad8da4daf2b5b71571fd75eecd27",
    "sha256": {
        str(p.relative_to(out)): digest(p)
        for p in [
            out / f
            for f in (
                "doom/column.c",
                "doom/column.h",
                "column.c.ir",
                "doom.s",
                "control.o",
                "mixed.o",
                "runner/src/runner.c",
                "runner/src/helper.c",
                "bridge.ir",
                "fifo.c",
                "pressure.ir",
                "pressure-call.ir",
                "bridge.s",
                "caller-probe-gcc.s",
                "control-bridge-gcc.s",
            )
        ]
    },
}
report["doom"] = {}
for frames, keys in [(168, "keys.txt"), (2000, "keys3.txt")]:
    runs = {}
    for name in ("control", "mixed"):
        filename = f"{name}-{frames}.json"
        data = json.loads((out / filename).read_text())
        assert data["frames"] == frames and data["status"] == "stopped at frame limit"
        assert data["image_sha256"] == digest(out / (name + ".o"))
        assert (
            data["wad_sha256"]
            == "7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d"
        )
        elf = out / (filename + ".elf")
        mapping = Path(str(elf) + ".map").read_text()
        (address,) = [
            int(s.split()[0], 16)
            for s in mapping.splitlines()
            if s.endswith(" _doom_column_c")
        ]
        if name == "mixed":
            assert any(
                row["name"].startswith("Ldoom_column_c_") for row in data["functions"]
            )
        hashes = [f["hash"] for f in data["per_frame"]]
        if name == "control":
            reference = hashes
        assert hashes == reference and len(hashes) == frames
        runs[name] = dict(
            address=hex(address),
            executable_bytes=text_size(elf),
            elf=digest(elf),
            **{k: data["per_frame_window"][k] for k in ("steps", "loads", "stores")},
        )
    report["doom"][frames] = dict(
        runs=runs,
        matched=len(reference),
        warm=data["warm"],
        hashes_sha256=hashlib.sha256("".join(hashes).encode()).hexdigest(),
        keys_sha256=digest(tools / keys),
        wad_sha256=data["wad_sha256"],
    )
report["saves"] = json.loads((out / "saves.json").read_text())
assert report["saves"]["runner_sha256"] == report["ram1"]["ir"]["sha256"]
(out / "study.json").write_text(json.dumps(report, indent=2) + "\n")
print("Verified study", out / "study.json")
