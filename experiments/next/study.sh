#!/usr/bin/env bash
# Enter with both twenty-function images and the patched compiler rebuilt.
set -euo pipefail
out="$1/next"
mkdir "$out"
cp "$1"/{ld,nm,control.o,final.o,gcc20.o} "$out/"
mkdir -p "$out/source/cross"
cp "$1/source/cross/ir960-front" "$out/source/cross/"
echo "Next ten directory $out"
bash experiments/tune/replay.sh "$out" final.168.1 final.2000.1
python3 experiments/next/rank.py "$out"
python3 experiments/next/redirect.py "$out"
common=(--rm --pull never --network none -v "$PWD:/port:ro" -v "$out:/out" -w /out)
tc=(docker run "${common[@]}" --platform linux/amd64 -v "$I960_WORK/tc:/work/tc:ro")
"${tc[@]}" -v "$I960_WORK/var/v20-patched3-mac/eng:/work/var/v20-patched3-mac/eng:ro" \
    -v "$I960_WORK/tree/game/doom:/work/tree/game/doom:ro" \
    -v "$I960_WORK/src/newlib-1.11.0:/work/src/newlib-1.11.0:ro" \
    i960-repro-toolchain:22.04 bash /port/experiments/next/pre.sh
python3 experiments/next/prepare.py "$out"
docker run "${common[@]}" --platform linux/arm64 -e FTLC_NOCACHE=1 alpine:3.22 sh /port/experiments/next/frontend.sh
"${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/next/gcc.sh
python3 experiments/next/lower.py "$out"
"${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/next/link.sh
if [[ ${2:-} == --four || ${2:-} == --six || ${2:-} == --cross || ${2:-} == --pairs || ${2:-} == --views || ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then
    python3 experiments/four/lower.py "$out"
    "${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/four/link.sh
fi
if [[ ${2:-} == --six || ${2:-} == --cross || ${2:-} == --pairs || ${2:-} == --views || ${2:-} == --frames || ${2:-} == --median || ${2:-} == --fast || ${2:-} == --lean || ${2:-} == --slim || ${2:-} == --swift ]]; then exec bash experiments/six/study.sh "$1" "$2"; fi
bash experiments/next/measure.sh "$out" "${2:-}"
