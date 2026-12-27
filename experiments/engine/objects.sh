#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
for unit in FixedMul doom_span doom_screen_copy boxes P_AproxDistance R_PointOnSide doom_nl_memcpy doom_nl_memset doom_column_c; do
    i960-elf-as -o "$unit.ir.o" "$unit.s"
    i960-coff-gcc -mrp -mold-align -O2 -funroll-loops -fno-strict-aliasing -ffreestanding -fno-builtin \
        -S "$unit.c" -o "$unit.gcc.s"
    i960-elf-as -o "$unit.gcc.o" "$unit.gcc.s"
    i960-elf-objcopy --wildcard --localize-symbol='*.lf' "$unit.gcc.o"
done
for factor in 2 4; do
    i960-elf-as -o "column$factor.obj" "column$factor.s"
done
for compiler in ir gcc; do
    i960-elf-ld -r -o "$compiler.units" *."$compiler".o
    i960-elf-nm -u "$compiler.units"
    i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "$compiler.elf" "$compiler.units"
    i960-elf-nm -n "$compiler.elf" > "$compiler.sym"
done
