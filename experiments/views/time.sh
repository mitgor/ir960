#!/usr/bin/env bash
# Every permutation once. Each process runs one complete route.
set -euo pipefail
out=$1
keys="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
trial=0
for round in "views pairs gcc30" "pairs gcc30 views" "gcc30 views pairs" \
             "gcc30 pairs views" "views gcc30 pairs" "pairs views gcc30"; do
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
