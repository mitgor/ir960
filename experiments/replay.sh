#!/usr/bin/env bash
# Run from the repository root with I960_ROOT and I960_WORK set.
set -euo pipefail
out=$1
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
wad="$I960_WORK/wad-pinned/freedoom1.wad"
for frames in 168 2000; do
    keys=keys.txt
    if [[ $frames == 2000 ]]; then keys=keys3.txt; fi
    for variant in control mixed; do
        pypy3 "$tools/doomrun.py" --image "$out/$variant.o" --ld "$out/ld" --nm "$out/nm" \
            --wad "$wad" --frames "$frames" --warm 8 --cache --keys "$(cat "$tools/$keys")" \
            --out "$out/$variant-$frames.json" > "$out/$variant-$frames.log" &
        if [[ $variant == control ]]; then first=$!; else second=$!; fi
    done
    wait "$first"
    wait "$second"
    python3 - "$out" "$frames" <<'PY'
import json,sys
from pathlib import Path
out,n=sys.argv[1:]
def hashes(v):
    data=json.loads((Path(out)/f"{v}-{n}.json").read_text())
    assert data["frames"]==len(data["per_frame"])==int(n), data["status"]
    return [f["hash"] for f in data["per_frame"]]
for i,(a,b) in enumerate(zip(hashes("control"),hashes("mixed")),1):
    if a!=b: raise SystemExit(f"first frame mismatch {i}: {a} != {b}")
print(n,"matching frames")
PY
done
