#!/usr/bin/env bash
# A separate archived route excluded from placement training and selection.
set -euo pipefail
out=$1
for trial in 1 2; do
    order=(sparse balance)
    if [[ $trial == 2 ]]; then order=(balance sparse); fi
    for v in "${order[@]}"; do
        pypy3 experiments/views/profile.py "$out" "$v" 512 "$trial" experiments/tune/route.txt >"$out/$v.512.$trial.log" 2>&1
    done
done
