#!/usr/bin/env bash
set -euo pipefail
dir=rtems/accele160/doom_ram
for n in 640 2000; do
    cp "route-$n.h" "$dir/route.h"
    for v in port o3; do
        python3 "$dir/build_runner.py" --engine "$v-hw.bin" --engine-record "$v-hw.json" \
            --engine-elf "$v-hw.elf" --toolchain-bin /work/tc/patched3/bin \
            --out "$v-$n" --continuous --cache-upper --engine-cached --hoist-frame-fnv
        grep _runner_bss_end "$v-$n/runner.symbols"
    done
done
