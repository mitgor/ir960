#!/bin/sh
set -eu
export PATH=/work/tc/patched3/bin:$PATH
cd "${OUTPUT_DIR:-/out}"
i960-coff-gcc -mrp -O2 -ffreestanding -S /port/kernels.c -o gcc.s
i960-coff-gcc -mrp -O2 -funroll-loops -ffreestanding -S /port/kernels.c -o hot.s
i960-coff-gcc -mrp -O2 -ffreestanding -S /port/caller.c -o caller.s
i960-elf-as -o caller.o caller.s
for name in gcc hot ir960; do
    i960-elf-as -o "$name.o" "$name.s"
    i960-elf-ld -Ttext=0x100000 -e _frame_fnv -o "$name.elf" "$name.o" caller.o
    i960-elf-nm -n "$name.elf" > "$name.sym"
    i960-elf-objdump -d "$name.elf" > "$name.dump"
done
