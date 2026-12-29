#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
export IR960_PROFILE_CPU=1
pair=experiments/jt/icache/offset-pair.sh
images=(sparse port o3)
reverse=(o3 port sparse)
if cmp -s "$out/sparse.o" "$out/port.o"; then
    images=(port o3)
    reverse=(o3 port)
fi
bash "$pair" "$out" 1 "${images[@]}"
bash "$pair" "$out" 2 "${reverse[@]}"
bash "$pair" "$out" 3 "${reverse[@]}"
bash "$pair" "$out" 4 "${images[@]}"
