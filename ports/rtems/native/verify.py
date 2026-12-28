"""Require actual control transfers into compiler-generated i960 RAM code."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from ports.rtems.check import run_board, check_report, symbol


def verify(out, emu):
    boot = (out.parent / "boot.bin").read_bytes()
    stop = symbol(out.parent / "boot.sym", "park")
    sym = out / "native-task.sym"
    end = symbol(sym, "__bss_end")
    payload = (out / "native-task.bin").read_bytes()
    expected = [9, 5868, 146, 0x49523936]
    check_report(run_board(emu, boot, payload, stop), end, expected)
    trace = run_board(out / "emu/build/accele160-emu", boot, payload, stop)
    check_report(trace, end, expected)
    start = symbol(sym, "_code")
    compiler = symbol(sym, "_ir960_compile")
    entries = Counter()
    inside = False
    calls = 0
    steps = 0
    for hit in re.finditer(r"^ip ([0-9a-f]{8})$", trace, re.M):
        ip = int(hit[1], 16)
        if ip == compiler:
            calls += 1
        generated = start <= ip < start + 16384
        if generated:
            steps += 1
            if not inside:
                entries[ip] += 1
        inside = generated
    counts = [entries[x] for x in sorted(entries)]
    if (
        calls != 9
        or len(counts) != 9
        or min(counts[:2]) <= 1
        or counts[2:] != [32, 33, 38, 38, 1, 1, 1]
    ):
        raise ValueError((calls, entries))
    summary = dict(
        sha256=hashlib.sha256(payload).hexdigest(),
        image_bytes=len(payload),
        compiler_calls=calls,
        emitted_bytes=expected[1],
        checks=expected[2],
        generated_instructions=steps,
        entries=dict(
            zip(
                (
                    "ir960_reg",
                    "ir960_mem",
                    "ring_space",
                    "ready_index",
                    "frame_fnv",
                    "stage_frame",
                    "column",
                    "copy_page",
                    "checked_page",
                ),
                counts,
            )
        ),
    )
    print(json.dumps(summary, indent=2))
    (out / "native-results.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    verify(*(Path(x) for x in sys.argv[1:]))
