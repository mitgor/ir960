#!/usr/bin/env bash
# Independent profile after timing, omitting the opaque viewport cache.
set -euo pipefail
out=$1
python3 - "$out" <<'PY'
from pathlib import Path
import sys
from experiments.frames.lower import generate
out = Path(sys.argv[1])
for name, asm in generate(out.parent, reuse=False).items():
    (out / (name + ".loops.s")).write_text(asm)
PY
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$(dirname "$out"):/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/frames/link.sh loops
for n in 2000 640; do
    key="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
    if [[ $n == 640 ]]; then key=experiments/three/route.txt; fi
    pypy3 experiments/views/profile.py "$out" loops "$n" 1 "$key" > "$out/loops.$n.1.log"
done
