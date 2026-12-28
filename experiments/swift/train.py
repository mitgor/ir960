"""Reproduce the light masks from two instrumented runs of the prior image.

Run separately from timing. No WAD bytes or framebuffer samples enter the
profile. The output only determines which light tables to build on demand.
"""

import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from experiments.views.record import digest, read, sha


def observe(heat, widths, t, mask, col, light, height, step):
    if not (1 <= height <= 168 and step > 11264):
        return
    assert 0 <= light < 32 and 0 <= col <= mask and 0 <= t < 2048
    assert widths.setdefault(t, mask + 1) == mask + 1
    heat[t, col, light] += height + 7


def hints(heat, widths):
    masks = {t: [0] * w for t, w in sorted(widths.items())}
    for (t, c, light), _ in heat.most_common(2700):
        masks[t][c] |= 1 << light
    return {str(k): v for k, v in masks.items() if any(v)}


def train(out):
    root = Path(os.environ["I960_ROOT"])
    tools = root / "docs/research/i960-doom-offline-profiler/tools"
    source = tools / "doomrun.py"
    ref = read(Path("results/slim.json"))
    for name, value in ref["profiler_sha256"].items():
        assert sha(tools / name) == value
    wad = Path(os.environ["I960_WORK"]) / "wad-pinned/freedoom1.wad"
    assert sha(wad) == ref["wad_sha256"]
    heat = Counter()
    widths = {}
    hook = """def sample_column(cpu):
    t,col,_,y,end,_,color,step=cpu.r[16:24]
    mask=cpu.rd32(cpu.rd32(sym['_texturewidthmask'])+4*t)
    base=cpu.rd32(sym['_ir_wall_live'])
    observe(heat,widths,t,mask,col&mask,(color-base)//256,(end-y+1)&0xffffffff,step)
cpu.watch[sym['_ir_tier']]=sample_column
"""
    marker = "import bisect as _bis"
    text = source.read_text()
    assert text.count(marker) == 1
    code = compile(text.replace(marker, hook + marker), str(source), "exec")
    for n, key in [
        (2000, tools / "keys3.txt"),
        (640, Path("experiments/three/route.txt")),
    ]:
        r = ref["doom"][str(n)]
        assert sha(key) == r["keys_sha256"]
        assert sha(out / "slim.o") == r["runs"]["slim"]["image_sha256"]
        with tempfile.TemporaryDirectory(dir=out) as d:
            old = sys.argv
            try:
                sys.argv = [
                    str(source),
                    "--image",
                    str(out / "slim.o"),
                    "--ld",
                    str(out / "ld"),
                    "--nm",
                    str(out / "nm"),
                    "--frames",
                    str(n),
                    "--warm",
                    "8",
                    "--cache",
                    "--wad",
                    str(wad),
                    "--keys",
                    key.read_text().strip(),
                    "--out",
                    str(Path(d) / "profile.json"),
                ]
                scope = dict(
                    __name__="__main__",
                    __file__=str(source),
                    heat=heat,
                    widths=widths,
                    observe=observe,
                )
                exec(code, scope)
            finally:
                sys.argv = old
            frames = scope["out"]["per_frame"]
            assert (
                len(frames) == n
                and digest("".join(f["hash"] for f in frames)) == r["hashes_sha256"]
            )
    return hints(heat, widths)


if __name__ == "__main__":
    result = train(Path(sys.argv[1]).resolve())
    assert result == json.loads(Path(__file__).with_name("lights.json").read_text())
    print("Lighting profile matches both training routes")
