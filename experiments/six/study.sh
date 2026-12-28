#!/usr/bin/env bash
# Enter with the prior 30-function engine and optimized control freshly rebuilt.
set -euo pipefail
out="$1/six"
mkdir "$out"
echo "Six-function benchmark $out"
cp "$1"/{ld,nm,control.o} "$out/"
python3 experiments/six/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/six/link.sh
if [[ ${2:-} == --cross || ${2:-} == --pairs || ${2:-} == --views || ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/cross/study.sh "$1" "$2"; fi
pypy3 experiments/engine/check.py "$out" candidate gcc30 previous sixcc
# Validate all four images before timing.
bash experiments/tune/replay.sh "$out" control.512.1 control.640.1 \
    candidate.168.1 previous.168.1 gcc30.168.1 sixcc.168.1 \
    candidate.512.1 previous.512.1 gcc30.512.1 sixcc.512.1
pypy3 experiments/six/direct.py "$out"
# Balanced four-treatment order. Every build occupies each slot once and
# follows each other build once within a round.
trial=0
for round in "candidate gcc30 sixcc previous" "gcc30 previous candidate sixcc" \
             "previous sixcc gcc30 candidate" "sixcc candidate previous gcc30"; do
    trial=$((trial+1))
    for variant in $round; do
        bash experiments/tune/replay.sh "$out" "$variant.2000.$trial" "$variant.640.$trial"
    done
done
python3 experiments/six/record.py "$out"
