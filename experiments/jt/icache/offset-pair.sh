#!/usr/bin/env bash
set -euo pipefail
out=$1
trial=$2
shift 2
for n in 640 2000; do
    keys=experiments/three/route.txt
    if [[ $n == 2000 ]]; then
        keys="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools/keys3.txt"
    fi
    for v in "$@"; do
        base="$out/$v.$n.$trial"
        echo "$(date +%T) $v $n $trial"
        python3 -c 'import json, os, time; print(json.dumps(dict(start=time.time(), cpus=os.cpu_count(), load=os.getloadavg())))' >"$base.host"
        pypy3 experiments/views/profile.py "$out" "$v" "$n" "$trial" "$keys" >"$base.log" 2>&1 || { tail -12 "$base.log" | cut -c1-160; exit 1; }
    done
done
