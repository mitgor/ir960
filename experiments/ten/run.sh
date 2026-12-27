#!/bin/bash
set -euo pipefail
out=$1
shift
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
for spec in "$@"; do
    variant=${spec%.*}
    trial=${spec#*.}
    for frames in 168 2000; do
        keys=keys.txt
        if [[ $frames = 2000 ]]; then keys=keys3.txt; fi
        dst="$out/$variant-$frames-$trial"
        echo "Replaying $spec, $frames frames"
        pypy3 experiments/ten/profile.py "$tools" --image "$out/$variant.o" --ld "$out/ld" --nm "$out/nm" \
          --wad "$I960_WORK/wad-pinned/freedoom1.wad" --frames "$frames" --warm 8 --cache --keys "$(cat "$tools/$keys")" \
          --out "$dst.json" > "$dst.log"
        python3 experiments/ten/verify.py "$out" "$variant" "$frames" "$trial"
    done
done
