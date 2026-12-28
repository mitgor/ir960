#!/usr/bin/env bash
# Run from the repository root via ./run.sh --engine.
set -euo pipefail
out=$1
export I960_WORK=$2
export I960_ROOT=${I960_ROOT:-"$(cd ../i960 && pwd)"}
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
python3 -m unittest discover -s tests
v="$I960_WORK/var/v20-patched3-mac"
src="$v/eng/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric"
cp "$v/plat/doom-platform.o" "$out/control.o"
cp "$out/source/cross/ir960-front" "$out/front"
cp experiments/link-tool "$out/ld"
cp experiments/link-tool "$out/nm"
python3 experiments/engine/units.py "$out" "$src" "$I960_WORK/src/newlib-1.11.0/newlib/libc/string" "$I960_ROOT/game/doom/columns"
python3 experiments/engine/redirect.py "$out"
mounts=(-v "$PWD:/port:ro" -v "$out:/out" -w /out)
docker run --rm --pull never --network none --platform linux/arm64 "${mounts[@]}" \
    -e FTLC_NOCACHE=1 alpine:3.22 sh /port/experiments/engine/frontend.sh
bash experiments/engine/lower.sh "$out"
docker run --rm --pull never --network none --platform linux/amd64 "${mounts[@]}" \
    -v "$I960_WORK/tc:/work/tc:ro" i960-repro-toolchain:22.04 bash -ec \
    'bash /port/experiments/engine/objects.sh; bash /port/experiments/engine/link.sh'
PYTHONPATH=. pypy3 experiments/engine/check.py "$out"
case ${3:-} in
    --top10|--tune|--three|--next|--four|--six|--cross|--pairs|--views|--frames|--median|--fast|--lean|--slim|--swift)
        exec bash experiments/ten/study.sh "$out" "$3"
        ;;
esac
bash experiments/engine/replay.sh "$out"
python3 experiments/engine/record.py "$out"
