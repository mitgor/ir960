#!/usr/bin/env bash
set -euo pipefail
out=$1
runs=(control.640.1)
trial=0
# Long replay and a new route. Rotate to balance the position of each build.
for round in "final seven gcc20" "seven gcc20 final" "gcc20 final seven"; do
    trial=$((trial+1))
    for variant in $round; do
        runs+=("$variant.2000.$trial" "$variant.640.$trial")
    done
done
# Validation only. Compare the earlier IR960 build on both timed routes too.
runs+=(tuned.2000.1 tuned.640.1 control.512.1)
for variant in seven gcc20 final; do
    runs+=("$variant.168.1" "$variant.512.1")
done
bash experiments/tune/replay.sh "$out" "${runs[@]}"
pypy3 experiments/three/direct.py "$out"
python3 experiments/three/record.py "$out"
