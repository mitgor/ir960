#!/usr/bin/env bash
# Called by run.sh after the checksummed frontend has been built.
set -euo pipefail
out=$1
unset PYTHONOPTIMIZE
python3 -m unittest discover -s tests
export I960_WORK=$2
export I960_ROOT=${I960_ROOT:-"$(cd ../i960 && pwd)"}
export SAV1=${SAV1:-"$I960_WORK/var/saves.0rUrjfBB"}
export DOOM2_WAD=${DOOM2_WAD:-"$HOME/games/doom/The Ultimate Doom Pack/The Ultimate Doom Pack/doom2.wad"}
export PYTHONDONTWRITEBYTECODE=1
tools="$I960_ROOT/docs/research/i960-doom-offline-profiler/tools"
src="$I960_ROOT/rtems/accele160"
mkdir -p "$out/doom" "$out/runner/src"
cp "$I960_ROOT/game/doom/columns/"column.[ch] "$out/doom/"
cp "$src/doom_ram/"{runner.c,runner.ld,app1.h,save_slot.h} "$out/runner/src/"
cp "$SAV1/runner-final/"{engine_stage_identity.h,runner_entry.o,engine_blob.o,heap.o,arena.o} "$out/runner/"
cp "$I960_WORK/var/v20-patched3-mac/plat/doom-platform.o" "$out/control.o"
cp experiments/link-tool "$out/ld"
cp experiments/link-tool "$out/nm"
python3 experiments/generate.py "$out" "$I960_ROOT"
python3 experiments/runner.py "$out/runner"
docker run --rm --platform linux/arm64 --network none -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out/source -e FTLC_NOCACHE=1 alpine:3.22 sh /port/experiments/front.sh
bash experiments/lower.sh "$out"
docker run --rm --platform linux/amd64 --network none -v "$I960_WORK/tc:/work/tc:ro" \
    -v "$I960_ROOT:/repo:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    i960-repro-toolchain:22.04 sh /port/experiments/link.sh
cmp "$out/runner/original/runner.bin" "$SAV1/runner-final/runner.bin"
PYTHONPATH="$src/ram_loader" python3 experiments/package.py "$out"
for v in 2 4 8 a s; do
    pypy3 bench.py "$out/v$v" > "$out/v$v/results.json"
done
PYTHONPATH=. pypy3 experiments/verify.py "$out" > "$out/report.json"
for v in original gcc ir; do
    pypy3 "$tools/check_key_ack.py" "$out/runner/$v" --columns
done
cc -O2 "$src/doom_dma/test_key_fifo.c" -o "$out/fifo-test"
"$out/fifo-test"
python3 -m unittest discover -s "$I960_ROOT/host/accele160/doom_native"
bash experiments/replay.sh "$out"
bash experiments/saves.sh "$out"
python3 experiments/record.py "$out"
