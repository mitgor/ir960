#!/bin/sh
set -eu
cd /out
export PATH=/work/tc/patched3/bin:$PATH
for f in 2 4 8 a s; do
    OUTPUT_DIR="/out/v$f" sh /port/assemble.sh
done
for name in doom fifo pressure pressure-call bridge runner/pages-ir; do
    i960-elf-as -o "$name.o" "$name.s"
done
for name in fifo fifo-caller caller-probe control-bridge; do
    i960-coff-gcc -mrp -O2 -ffreestanding -S "$name.c" -o "$name-gcc.s"
    i960-elf-as -o "$name-gcc.o" "$name-gcc.s"
done
for variant in gcc ir; do
    if [ "$variant" = gcc ]; then
        set -- fifo-gcc.o control-bridge-gcc.o
    else
        set -- fifo.o bridge.o pressure.o pressure-call.o
    fi
    i960-elf-ld -Ttext=0x100000 -e _start0 -Map "$variant.map" -o "$variant.elf" \
        caller-probe-gcc.o fifo-caller-gcc.o "$@"
    i960-elf-nm -n "$variant.elf" > "$variant.sym"
    i960-elf-objdump -d "$variant.elf" > "$variant.dump"
done
i960-elf-ld -Ttext=0x100000 -e _doom_column_c -o doom.elf doom.o
i960-elf-nm -n doom.elf > doom.sym
i960-elf-objcopy --weaken-symbol=_doom_column_c control.o weak.o
i960-elf-ld -r -Map mixed.map -o mixed.o weak.o doom.o
i960-elf-nm mixed.o | grep ' T _doom_column_c$'
i960-elf-objdump -d mixed.o > mixed.dump
sed -n '1,2p; /^void copy_page/,$p' /port/kernels.c > runner/pages.c
i960-coff-gcc -mrp -Os -fno-builtin -ffreestanding -c runner/pages.c -o runner/pages-gcc.o
sh /port/experiments/link-runner.sh
