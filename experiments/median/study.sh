#!/usr/bin/env bash
# Enter with the baseline and GCC rebuilt from the same translation units.
set -euo pipefail
out="$1/median"
mkdir "$out"
echo "Median complete 3D frame benchmark $out"
cp "$1"/frames/{ld,nm,control.o} "$out/"
cp "$1"/frames/{frames,gcc30}.{o,sym,elf} "$out/"
python3 experiments/median/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/median/link.sh
if [[ ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/fast/study.sh "$1" "$2"; fi
pypy3 experiments/engine/check.py "$out" median frames gcc30
bash experiments/tune/replay.sh "$out" control.512.1 median.168.1 frames.168.1 gcc30.168.1 \
    median.512.1 frames.512.1 gcc30.512.1
pypy3 experiments/median/direct.py "$out"
bash experiments/views/time.sh "$out" median frames
python3 experiments/median/record.py "$out"
