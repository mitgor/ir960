#!/usr/bin/env bash
set -euo pipefail
out="$1/views"
mkdir "$out"
echo "3D benchmark $out"
cp "$1"/pairs/{ld,nm,control.o} "$out/"
cp "$1"/pairs/{pairs,gcc30}.{o,sym,elf} "$out/"
python3 experiments/views/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/views/link.sh
if [[ ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/frames/study.sh "$1" "$2"; fi
pypy3 experiments/engine/check.py "$out" views pairs gcc30
bash experiments/tune/replay.sh "$out" control.512.1 views.168.1 pairs.168.1 gcc30.168.1 \
    views.512.1 pairs.512.1 gcc30.512.1
pypy3 experiments/views/direct.py "$out"
bash experiments/views/time.sh "$out"
python3 experiments/views/record.py "$out"
