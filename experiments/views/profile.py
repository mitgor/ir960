"""Measure renderer and complete-frame intervals in a fresh emulator process."""

import hashlib
import json
import os
import sys
from pathlib import Path


def instrument(program):
    # Use the profiler's existing phase boundaries. Timing once per transition
    # avoids adding work to the guest instruction loop.
    def replace(marker, code):
        nonlocal program
        if program.count(marker) != 1:
            raise ValueError(f"unrecognized profiler near {marker!r}")
        program = program.replace(marker, code)

    replace(
        "def w_view(c): switch(c, 1)",
        """def w_view(c):
    assert phase['cur'] == 0 and 'view' not in state
    switch(c, 1)
    state['view'] = (c.steps, time.perf_counter_ns())""",
    )
    replace(
        "    if phase['cur'] == 3: switch(c, 0)",
        """    if phase['cur'] == 3:
        stop = time.perf_counter_ns()
        steps, start = state.pop('view')
        assert 'render' not in state
        state['render'] = (c.steps - steps, stop - start)
        switch(c, 0)""",
    )
    marker = "        if f >= a.frames:"
    replace(
        marker,
        """        now = time.perf_counter_ns()
        assert 'view' not in state
        steps, ns = state.pop('render', (0, 0))
        if f > a.warm:
            state['per_frame'][-1].update(render_steps=steps, render_ns=ns,
                                          frame_ns=now-state['previous_ns'])
        state['previous_ns'] = now
        for key in ('imiss', 'dmiss_rd', 'dmiss_wr'):
            value = getattr(c, key)
            if f > a.warm:
                state['per_frame'][-1][key] = value - state[key]
            state[key] = value
"""
        + marker,
    )
    if os.environ.get("IR960_PROFILE_CPU") == "1":
        # Sample only at the existing complete-frame boundary. The decision
        # uses elapsed time, even when the host schedules other jobs.
        marker = "        state['previous_ns'] = now"
        replace(
            marker,
            marker
            + """
        cpu_now = time.process_time_ns()
        if f > a.warm:
            state['per_frame'][-1]['cpu_ns'] = cpu_now - state['previous_cpu_ns']
        state['previous_cpu_ns'] = cpu_now""",
        )
    return program


def main():
    directory, variant, n, trial, key = sys.argv[1:]
    tools = (
        Path(os.environ["I960_ROOT"]) / "docs/research/i960-doom-offline-profiler/tools"
    )
    source = tools / "doomrun.py"
    out = Path(directory)
    dest = out / f"{variant}.{n}.{trial}.json"
    reference = json.loads(Path("results/pairs.json").read_text())
    row = reference["doom"][n]
    for name, digest in reference["profiler_sha256"].items():
        assert hashlib.sha256((tools / name).read_bytes()).hexdigest() == digest
    assert hashlib.sha256(Path(key).read_bytes()).hexdigest() == row["keys_sha256"]
    sys.argv = [
        str(source),
        "--image",
        str(out / (variant + ".o")),
        "--ld",
        str(out / "ld"),
        "--nm",
        str(out / "nm"),
        "--frames",
        n,
        "--warm",
        "8",
        "--cache",
        "--wad",
        str(Path(os.environ["I960_WORK"]) / "wad-pinned/freedoom1.wad"),
        "--keys",
        Path(key).read_text().strip(),
        "--out",
        str(dest),
    ]
    if variant in ("lean", "slim", "swift"):
        sys.argv.extend(
            [
                "--peek",
                "_ir_hits,_ir_flat_count,_ir_shade_count,_ir_lit_count,_ir_tex_count",
            ]
        )
    if variant == "fast":
        sys.argv.extend(["--peek", "_ir_hits,_ir_flat_count,_ir_shade_count"])
    if variant in ("frames", "median"):
        sys.argv.extend(["--peek", "_ir_hits"])
    scope = {"__name__": "__main__", "__file__": str(source)}
    exec(compile(instrument(source.read_text()), str(source), "exec"), scope)
    data = scope["out"]
    assert data["frames"] == int(n) and data["wad_sha256"] == reference["wad_sha256"]
    hashes = "".join(f["hash"] for f in data["per_frame"])
    assert hashlib.sha256(hashes.encode()).hexdigest() == row["hashes_sha256"]
    views = [f for f in data["per_frame"][8:] if f["render_steps"]]
    total = sum(f["render_steps"] for f in views)
    assert total == sum(d["steps"] for d in scope["phase"]["acc"][1:])
    fps = len(views) * 1e9 / sum(f["render_ns"] for f in views)
    print(
        variant,
        n,
        trial,
        len(views),
        "views",
        round(total / len(views), 2),
        "instructions/view",
        round(fps, 2),
        "renderer FPS",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
