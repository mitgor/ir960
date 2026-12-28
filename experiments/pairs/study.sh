#!/usr/bin/env bash
# The previous experiment rebuilt both historical controls.
set -euo pipefail
out="$1/pairs"
mkdir "$out"
echo "Paired-pixel benchmark $out"
cp "$1"/{ld,nm,control.o} "$out/"
cp "$1"/cross/{cross,gcc30}.{o,elf,sym} "$out/"
python3 experiments/pairs/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/pairs/link.sh
if [[ ${2:-} == --views || ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/views/study.sh "$1" "$2"; fi
pypy3 experiments/engine/check.py "$out" pairs compiler cross gcc30
bash experiments/tune/replay.sh "$out" control.512.1 control.640.1 \
    pairs.168.1 compiler.168.1 cross.168.1 gcc30.168.1 \
    pairs.512.1 compiler.512.1 cross.512.1 gcc30.512.1
pypy3 experiments/pairs/direct.py "$out"
# One instruction profile per route isolates the optional automap cache.
bash experiments/tune/replay.sh "$out" compiler.2000.1 compiler.640.1
trial=0
for round in "pairs cross gcc30" "cross gcc30 pairs" "gcc30 pairs cross" \
             "gcc30 cross pairs" "pairs gcc30 cross" "cross pairs gcc30"; do
    trial=$((trial+1))
    for variant in $round; do
        bash experiments/tune/replay.sh "$out" "$variant.2000.$trial" "$variant.640.$trial"
    done
done
python3 experiments/pairs/record.py "$out"
