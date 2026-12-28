#!/bin/sh
# Rebuild the entire profile using GCC alone, including the chain unit.
set -eu
for v in all_o2 all_unrolled; do
    flags=-O2
    if [ "$v" = all_unrolled ]; then flags="-O2 -funroll-loops"; fi
    mkdir "$v"
    ln -s /i960/artifacts/rtems-20261011/sources "$v/sources"
    ACCELE_EXP_CFLAGS="$flags" python3 -B /i960/rtems/build.py --profile accele160 \
        --work "$PWD/$v" --cross /work/tc/patched3/bin/i960-coff- >"$v.log" 2>&1 || { tail -30 "$v.log"; exit 1; }
    unlink "$v/sources"
    cp "$v/accele160/kernel.map" "$v.map"
    cp "$v/accele160/kernel.bin" "$v.bin"
    cp "$v/accele160/kernel.symbols" "$v.sym"
done
# Use the same optimized startup and kernel in the paired IR960 builds.
for v in all_o2 all_unrolled; do
    base="$v/accele160"
    pair="ir_$v"
    cp "$base/librtems-bounded.a" "$pair.a"
    i960-elf-ar rcs "$pair.a" ir/*.o
    i960-elf-ld -T /i960/rtems/accele160/link.ld -Map="$pair.map" -o "$pair.elf" \
        "$base/app.o" "$base/context.o" "$base/libc.o" "$base/start.o" "$pair.a"
    i960-elf-objcopy -O binary "$pair.elf" "$pair.bin"
    i960-elf-nm -n "$pair.elf" >"$pair.sym"
done
