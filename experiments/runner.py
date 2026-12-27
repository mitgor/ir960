"""Generate the helper variant from the actual SAV1 runner. Keep publication in GCC."""

import sys
from pathlib import Path

out = Path(sys.argv[1])
s = (out / "src/runner.c").read_text()
a = s.index("#ifdef DOOM_SELECT_FRAME_FNV", s.index("/* PIATVR exposes"))
b = s.index("\n    }\n#ifndef DOOM_HOIST_FRAME_FNV", a)
s = (
    s[:a]
    + """        if (checked) frame_hash = checked_page(to, from, frame_hash);
        else copy_page(to, from);"""
    + s[b:]
)
(out / "src/helper.c").write_text(
    """
extern unsigned checked_page(volatile unsigned *, const volatile unsigned *, unsigned);
extern void copy_page(volatile unsigned *, const volatile unsigned *);
"""
    + s
)
