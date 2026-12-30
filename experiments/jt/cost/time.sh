#!/usr/bin/env bash
set -euo pipefail
out=$1
trial=$2
shift 2
for v in "$@"; do
    for n in 640 2000; do
        keys="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
        if [[ $n == 640 ]]; then keys=experiments/three/route.txt; fi
        echo "$(date +%T) $v $n $trial"
        log="$out/$v.$n.$trial.log"
        pypy3 experiments/views/profile.py "$out" "$v" "$n" "$trial" "$keys" >"$log" 2>&1 || { tail -12 "$log" | cut -c1-160; exit 1; }
    done
done
