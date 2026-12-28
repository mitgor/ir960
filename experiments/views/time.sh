#!/usr/bin/env bash
# Every permutation once. Each process runs one complete route.
set -euo pipefail
out=$1
keys="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
candidate=${2:-views}
previous=${3:-pairs}
trial=0
for round in "$candidate $previous gcc30" "$previous gcc30 $candidate" "gcc30 $candidate $previous" \
             "gcc30 $previous $candidate" "$candidate gcc30 $previous" "$previous $candidate gcc30"; do
    trial=$((trial+1))
    for variant in $round; do
        for n in 2000 640; do
            key=$keys
            if [[ $n == 640 ]]; then key=experiments/three/route.txt; fi
            pypy3 experiments/views/profile.py "$out" "$variant" "$n" "$trial" "$key" \
                > "$out/$variant.$n.$trial.log"
        done
    done
done
