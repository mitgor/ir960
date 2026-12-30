"""Plan the static data offset and audit the matched Doom replays."""

import json
from pathlib import Path
import re
import sys

from experiments.jt.icache.record import record, analyze, read, sha
from tools.data_order import slide


def static_range(path):
    text = path.read_text()
    [(start, _)] = re.findall(r"^\.data\s+(0x\w+)\s+(0x\w+)$", text, re.M)
    [(bss, size)] = re.findall(r"^\.bss\s+(0x\w+)\s+(0x\w+)$", text, re.M)
    return int(start, 16), int(bss, 16) + int(size, 16)


def plan(out, key="flags"):
    start, end = static_range(out / f"{key}.640.train.json.elf.map")
    trace = out / f"{key}.refs"
    obj = out / f"{key}.o"
    data = read(out / f"{key}.640.train.json")
    assert data["image_sha256"] == sha(obj)
    result = slide(start, end, trace.read_bytes())
    result.update(trace_sha256=sha(trace), image_sha256=sha(obj))
    (out / "layout.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["padding"])


def report(out):
    result = record(out, ("balance",), "balance-time.sh", ("sparse",), control="sparse")
    layout = result["layout"] = read(out / "layout.json")
    new_range = static_range(out / "balance.640.1.json.elf.map")
    assert new_range == tuple(layout[k] + layout["padding"] for k in ("start", "end"))
    ref = read(Path("results/swift.json"))
    # This additional script was excluded from training and the two-route decision.
    extra = result["validation_512"] = {
        k: ref["doom"]["512"][k]
        for k in ("keys_sha256", "hashes_sha256", "frames_matched")
    }
    runs = extra["runs"] = {}
    ids = None
    for key in ("sparse", "balance"):
        run = runs[key] = analyze(out, key, 512, ref, count=2)
        assert run["image_sha256"] == result["doom"]["640"]["runs"][key]["image_sha256"]
        frames = [
            f
            for f in read(out / f"{key}.512.1.json")["per_frame"][8:]
            if f["render_steps"]
        ]
        current = [f["frame"] for f in frames]
        if ids is None:
            ids = current
        assert ids == current and len(ids) == run["complete_3d"]["frames"]
        run["complete_3d"]["below_300k"] = sum(f["steps"] < 300000 for f in frames)
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Selected", result["selected"])


if __name__ == "__main__":
    {"plan": plan, "report": report}[sys.argv[1]](Path(sys.argv[2]))
