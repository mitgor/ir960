#!/usr/bin/env bash
set -euo pipefail
out=$1
for trial in 1 2; do
    order="jt o3 hybrid general swift o2"
    if [[ $trial == 2 ]]; then order="o2 swift general hybrid o3 jt"; fi
    if [[ ${2:-} == plain ]]; then order=plain; fi
    for n in 640 2000; do
        keys="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
        if [[ $n == 640 ]]; then keys=experiments/three/route.txt; fi
        for variant in $order; do
            echo "$(date +%T) $variant $n $trial"
            log="$out/$variant.$n.$trial.log"
            pypy3 experiments/views/profile.py "$out" "$variant" "$n" "$trial" "$keys" >"$log" 2>&1 || { tail -12 "$log" | cut -c1-160; exit 1; }
        done
    done
done
