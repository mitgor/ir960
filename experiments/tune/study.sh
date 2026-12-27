#!/usr/bin/env bash
set -euo pipefail
out=$1
trial=0
runs=()
for round in "tuned ir20 gcc10" "ir20 gcc10 tuned" "gcc10 tuned ir20"; do
    trial=$((trial + 1))
    for variant in $round; do
        runs+=("$variant.168.$trial" "$variant.2000.$trial")
    done
done
# Separate validation. One pass per build, excluded from FPS comparisons.
runs+=(seven.168.1 seven.2000.1)
for variant in control gcc20 gcc10 ir20 tuned mix seven; do
    runs+=("$variant.512.1")
done
bash experiments/tune/replay.sh "$out" "${runs[@]}"
# Alternating pairs on the independent route. Exclude validation pass 1.
bash experiments/tune/replay.sh "$out" \
    gcc20.512.2 tuned.512.2 tuned.512.3 gcc20.512.3 \
    gcc20.512.4 tuned.512.4 tuned.512.5 gcc20.512.5
python3 experiments/tune/record.py "$out"
