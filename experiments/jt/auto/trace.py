"""Capture instruction-line changes on the short training route only."""

from array import array
import hashlib
import json
import os
from pathlib import Path
import sys
import types

from experiments.views import profile

# Three four-view samples. Profiling runs are never used as timing trials.
STARTS = (9, 300, 560)


def main(out, variant):
    tools = (
        Path(os.environ["I960_ROOT"]) / "docs/research/i960-doom-offline-profiler/tools"
    )
    source = tools / "i960fast.py"
    cpu = types.ModuleType("i960fast")
    cpu.__file__ = str(source)
    expected = json.loads(Path("results/pairs.json").read_text())["profiler_sha256"]
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected[source.name]:
        raise ValueError("unrecognized i960 emulator")
    program = raw.decode()
    marker = "lastiline = il; s = il & imask"
    assert program.count(marker) == 1
    program = program.replace(
        marker,
        marker + "\n                        if tracing: lines.append(il - (tb >> 4))",
    )
    cpu.tracing = False
    cpu.lines = array("I")
    exec(compile(program, str(source), "exec"), cpu.__dict__)
    sys.modules["i960fast"] = cpu
    original = profile.instrument

    def trace(program):
        marker = "        if f >= a.frames:"
        assert program.count(marker) == 1
        return original(program).replace(
            marker,
            f"""
        import i960fast
        i960fast.tracing = any(start <= f+1 < start+4 for start in {STARTS})
"""
            + marker,
        )

    profile.instrument = trace
    sys.argv = [
        sys.argv[0],
        str(out),
        variant,
        "640",
        "train",
        "experiments/three/route.txt",
    ]
    profile.main()
    assert cpu.lines.itemsize == 4 and sys.byteorder == "little"
    (out / (variant + ".lines")).write_bytes(cpu.lines.tobytes())


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
