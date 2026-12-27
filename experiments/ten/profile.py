"""Instrument a local copy of the interpreter at its frame boundary."""

import sys
from pathlib import Path

tools = Path(sys.argv.pop(1))
source = tools / "doomrun.py"
program = source.read_text()


def insert(marker, lines):
    global program
    if program.count(marker) != 1:
        raise ValueError(f"unknown profiler version at {marker!r}")
    program = program.replace(marker, lines + marker)


insert(
    "        if f >= a.frames:\n",
    """        if f == a.warm: state['start_ns'] = time.perf_counter_ns()
        if f == a.frames: state['end_ns'] = time.perf_counter_ns()
""",
)
insert(
    "           per_frame=state['per_frame']",
    """           elapsed_ns=state.get('end_ns',0)-state.get('start_ns',0),
""",
)
# Count the entire function, including IR960-generated local basic block
# labels. Keep all symbols instead of truncating to 120 by modeled cycles.
insert(
    "and not LOCAL.match(n)",
    "and not re.match(r'^L[A-Za-z_]\\w*_(?:b[0-9]+|select[0-9]+|str[0-9]+)',n) ",
)
program = program.replace("functions=res[:120]", "functions=res")
exec(
    compile(program, str(source), "exec"),
    {"__name__": "__main__", "__file__": str(source)},
)
