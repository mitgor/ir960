#!/usr/bin/env bash
# Enter with both controls rebuilt by --six from the same translation units.
set -euo pipefail
out="$1/cross"
mkdir "$out"
echo "Cross-function benchmark $out"
cp "$1"/{ld,nm,control.o} "$out/"
cp "$1/six"/gcc30.{o,elf,sym} "$out/"
for suffix in o elf sym; do cp "$1/six/candidate.$suffix" "$out/prior.$suffix"; done
python3 experiments/cross/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/cross/link.sh
if [[ ${2:-} == --pairs || ${2:-} == --views || ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/pairs/study.sh "$1" "$2"; fi
pypy3 experiments/engine/check.py "$out" cross prior gcc30
bash experiments/tune/replay.sh "$out" control.512.1 control.640.1 \
    cross.168.1 prior.168.1 gcc30.168.1 cross.512.1 prior.512.1 gcc30.512.1
pypy3 experiments/cross/direct.py "$out"
# Every permutation once, each build in each position twice.
trial=0
for round in "cross prior gcc30" "prior gcc30 cross" "gcc30 cross prior" \
             "gcc30 prior cross" "cross gcc30 prior" "prior cross gcc30"; do
    trial=$((trial+1))
    for variant in $round; do
        bash experiments/tune/replay.sh "$out" "$variant.2000.$trial" "$variant.640.$trial"
    done
done
python3 experiments/cross/record.py "$out"
