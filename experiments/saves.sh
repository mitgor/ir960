#!/usr/bin/env bash
set -euo pipefail
out=$1
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
cp "$SAV1/native-bal/doom-platform.o" "$out/sav1.o"
pypy3 "$tools/check_saves.py" --image "$out/sav1.o" --runner "$out/runner/ir" \
    --ld "$out/ld" --nm "$out/nm" --wad "$DOOM2_WAD" --out "$out/saves.json"
