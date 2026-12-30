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


def main(out, variant, data=False):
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
    if data:
        marker = "dl = addr >> 4; s = dl & dmask; wb = 1 << ((addr >> 2) & 3)"
        capture = """
                            if tracing and not pinned[dl]:
                                lines.append(addr | ((op & 2) << 30))
                                lines.append(ip)"""
    else:
        marker = "lastiline = il; s = il & imask"
        capture = "\n                        if tracing: lines.append(il - (tb >> 4))"
    assert program.count(marker) == 1
    program = program.replace(marker, marker + capture)
    cpu.tracing = False
    cpu.lines = array("I")
    exec(compile(program, str(source), "exec"), cpu.__dict__)
    sys.modules["i960fast"] = cpu
    original = profile.instrument

    def trace(program):
        marker = "        if f >= a.frames:"
        assert program.count(marker) == 1
        # PyPy may retain the profile output file during tracing.
        dump = "json.dump(out, open(a.out, 'w'), indent=1)"
        assert program.count(dump) == 1
        program = program.replace(
            dump, "with open(a.out, 'w') as stream: json.dump(out, stream, indent=1)"
        )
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
    (out / (variant + (".refs" if data else ".lines"))).write_bytes(cpu.lines.tobytes())


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
