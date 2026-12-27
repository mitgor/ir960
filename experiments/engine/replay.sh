#!/usr/bin/env bash
set -euo pipefail
out=$1
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
run() {
    local variant=$1 frames=$2 key=keys.txt
    if [[ $frames = 2000 ]]; then key=keys3.txt; fi
    pypy3 experiments/engine/profile.py "$tools" --image "$out/$variant.o" --ld "$out/ld" --nm "$out/nm" \
      --wad "$I960_WORK/wad-pinned/freedoom1.wad" --frames "$frames" --warm 8 --cache --keys "$(cat "$tools/$key")" \
      --out "$out/$variant-$frames.json" > "$out/$variant-$frames.log"
}
for frames in 168 2000; do
    for group in "control column engine" "engine2 engine4" "hotengine hot full"; do
        jobs=()
        for v in $group; do run "$v" "$frames" & jobs+=("$!"); done
        for pid in "${jobs[@]}"; do wait "$pid"; done
    done
    python3 experiments/engine/report.py "$out" "$frames"
done
