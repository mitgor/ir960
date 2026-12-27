"""Run the original interpreter and save untruncated dynamic entry counts."""

import json
import runpy
import sys
from pathlib import Path

tools = Path(sys.argv.pop(1))
state = runpy.run_path(str(tools / "doomrun.py"), run_name="__main__")
cpu = state["cpu"]
hits = {
    name: cpu.cnt[(addr - state["TEXT"]) // 4]
    for addr, t, name in state["syms"]
    if t in "tT" and state["TEXT"] <= addr < state["tend"]
}
Path(state["a"].out + ".entries").write_text(json.dumps(hits))
