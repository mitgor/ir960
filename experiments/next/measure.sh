#!/usr/bin/env bash
set -euo pipefail
out=$1
runs=(control.640.1)
trial=0
for round in "ir30 matched gcc30" "matched gcc30 ir30" "gcc30 ir30 matched"; do
    trial=$((trial+1))
    for variant in $round; do
        runs+=("$variant.2000.$trial" "$variant.640.$trial")
    done
done
runs+=(control.512.1)
for variant in matched gcc30 ir30; do
    runs+=("$variant.168.1" "$variant.512.1")
done
bash experiments/tune/replay.sh "$out" "${runs[@]}"
# Complete all six orders for the noisier 640-frame script.
bash experiments/tune/replay.sh "$out" \
    gcc30.640.4 matched.640.4 ir30.640.4 \
    ir30.640.5 gcc30.640.5 matched.640.5 \
    matched.640.6 ir30.640.6 gcc30.640.6
pypy3 experiments/next/direct.py "$out"
python3 experiments/next/record.py "$out"
