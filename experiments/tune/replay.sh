#!/usr/bin/env bash
set -euo pipefail
out=$1
shift
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
for spec in "$@"; do
    IFS=. read -r variant frames trial <<< "$spec"
    case $frames in
        168) key="$tools/keys.txt" ;;
        2000) key="$tools/keys3.txt" ;;
        512) key=experiments/tune/route.txt ;;
        640) key=experiments/three/route.txt ;;
        *) exit 2 ;;
        *) exit 2 ;;
    esac
    dst="$out/$spec"
    echo "Replaying $spec"
    pypy3 experiments/ten/profile.py "$tools" --image "$out/$variant.o" --ld "$out/ld" --nm "$out/nm" \
      --wad "$I960_WORK/wad-pinned/freedoom1.wad" --frames "$frames" --warm 8 --cache --keys "$(cat "$key")" \
      --out "$dst.json" > "$dst.log"
    python3 experiments/tune/verify.py "$out" "$spec" "$key"
done
